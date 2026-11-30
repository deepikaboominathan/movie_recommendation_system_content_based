"""Load, validate and clean the Tamil movie CSV.

The rest of the backend never touches the raw CSV. It receives a
``MovieDataset`` that contains:

* ``frame``   - a cleaned pandas DataFrame (used by the ML code in the next phase)
* ``movies``  - the same rows as validated ``Movie`` objects (used by the API)
* ``report``  - counts of what was dropped or blanked, for logs and tests

Rules: problems with the file itself (missing, unreadable, wrong columns) raise
``DatasetError``. Problems with individual rows (blank title, impossible rating,
duplicate movie) are fixed or skipped and recorded in the report.
"""

from __future__ import annotations

import logging
import math
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from config import configure_logging, get_settings
from schemas import Movie

logger = logging.getLogger("tamilflix.data")

REQUIRED_COLUMNS = ("MovieName", "Genre", "Rating", "Director", "Actor", "PeopleVote", "Year")
OPTIONAL_COLUMNS = ("Hero_Rating", "movie_rating", "content_rating")

# Different spellings of the same genre are merged so they behave as one.
# Edit this table if you spot more near-duplicates in your data.
GENRE_ALIASES = {
    "period": "Historical",
    "sci fi": "Sci-Fi",
    "sci-fi": "Sci-Fi",
    "scifi": "Sci-Fi",
    "biopic": "Biography",
}
# A specific genre also counts as its broader parent (for filtering and similarity),
# while the movie still *displays* the specific one.
GENRE_PARENTS = {"Dark Comedy": "Comedy"}

_MISSING_TEXT = {"", "nan", "none", "null", "n/a"}
MIN_YEAR = 1900

FRAME_COLUMNS = [
    "id",
    "title",
    "genres",
    "genre_tokens",
    "year",
    "rating",
    "votes",
    "director",
    "actor",
    "actor_rating",
    "rating_label",
    "certificate",
]
_NUMERIC_COLUMNS = ["year", "rating", "votes", "actor_rating"]


class DatasetError(RuntimeError):
    """The dataset file is missing, unreadable or has the wrong columns."""


# --------------------------------------------------------------------------- #
# Result objects
# --------------------------------------------------------------------------- #
@dataclass
class LoadReport:
    source: str
    rows_read: int = 0
    rows_kept: int = 0
    dropped_missing_title: int = 0
    dropped_duplicates: int = 0
    invalid_values_blanked: int = 0
    missing_by_field: dict[str, int] = field(default_factory=dict)

    def summary(self) -> str:
        return (
            f"read={self.rows_read} kept={self.rows_kept} "
            f"dropped_missing_title={self.dropped_missing_title} "
            f"dropped_duplicates={self.dropped_duplicates} "
            f"invalid_values_blanked={self.invalid_values_blanked}"
        )


@dataclass(frozen=True)
class MovieDataset:
    frame: pd.DataFrame
    movies: tuple[Movie, ...]
    report: LoadReport
    id_to_pos: dict[str, int]

    def __len__(self) -> int:
        return len(self.movies)

    def position_of(self, movie_id: str) -> int | None:
        """Row position of a movie id (same index in ``frame`` and ``movies``)."""
        return self.id_to_pos.get(movie_id)

    def get(self, movie_id: str) -> Movie | None:
        pos = self.id_to_pos.get(movie_id)
        return None if pos is None else self.movies[pos]


# --------------------------------------------------------------------------- #
# Cell-level cleaning helpers
# --------------------------------------------------------------------------- #
def _clean_text(value: object) -> str | None:
    """Collapse whitespace; turn blanks and 'nan'/'none'/'null' into None."""
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return None if text.lower() in _MISSING_TEXT else text


def _bounded_number(
    value: object, low: float, high: float, report: LoadReport
) -> float | None:
    """Parse a number and keep it only if it lies in [low, high].

    Missing -> None. Unparsable or out-of-range -> None, and counted in the report.
    """
    text = _clean_text(value)
    if text is None:
        return None
    try:
        number = float(text.replace(",", ""))
    except ValueError:
        report.invalid_values_blanked += 1
        return None
    if not math.isfinite(number) or not (low <= number <= high):
        report.invalid_values_blanked += 1
        return None
    return number


def _parse_genres(value: object) -> tuple[list[str], list[str]]:
    """'Dark Comedy/Drama' -> (['Dark Comedy', 'Drama'], ['Dark Comedy', 'Comedy', 'Drama'])."""
    text = _clean_text(value)
    if text is None:
        return [], []
    genres: list[str] = []
    for part in text.split("/"):
        name = _clean_text(part)
        if name is None:
            continue
        canonical = GENRE_ALIASES.get(name.lower(), name.title())
        if canonical not in genres:
            genres.append(canonical)
    tokens = list(genres)
    for genre in genres:
        parent = GENRE_PARENTS.get(genre)
        if parent and parent not in tokens:
            tokens.append(parent)
    return genres, tokens


def slugify(title: str) -> str:
    """'Sivaji: The Boss' -> 'sivaji-the-boss'."""
    text = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
    text = text.lower().replace("'", "")
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "movie"


def _assign_ids(titles: list[str], years: list[int | None]) -> list[str]:
    """Unique, stable ids. Titles that collide get the year appended (billa-1980)."""
    bases = [slugify(t) for t in titles]
    counts = Counter(bases)
    used: set[str] = set()
    ids: list[str] = []
    for base, year in zip(bases, years):
        candidate = f"{base}-{year}" if counts[base] > 1 and year is not None else base
        n = 2
        while candidate in used:
            candidate = f"{base}-{n}"
            n += 1
        used.add(candidate)
        ids.append(candidate)
    return ids


# --------------------------------------------------------------------------- #
# File reading
# --------------------------------------------------------------------------- #
def _read_raw(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise DatasetError(f"Dataset file not found: {path}")
    try:
        # dtype=str + keep_default_na=False: read every cell as plain text so
        # that all cleaning happens in one place (this file), not in pandas.
        raw = pd.read_csv(
            path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",  # also handles the BOM that Excel adds
            skipinitialspace=True,
        )
    except pd.errors.EmptyDataError as exc:
        raise DatasetError(f"Dataset file is empty: {path}") from exc
    except (pd.errors.ParserError, UnicodeDecodeError, OSError) as exc:
        raise DatasetError(f"Could not read dataset {path}: {exc}") from exc

    raw.columns = [str(c).strip() for c in raw.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        raise DatasetError(
            f"Dataset is missing required column(s): {', '.join(missing)}. "
            f"Columns found: {', '.join(raw.columns)}"
        )
    return raw


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def load_dataset(path: Path | str | None = None) -> MovieDataset:
    """Read and clean the CSV (default path comes from config)."""
    source = Path(path) if path is not None else get_settings().data_path
    raw = _read_raw(source)
    report = LoadReport(source=str(source), rows_read=len(raw))
    max_year = date.today().year + 2

    rows: list[dict] = []
    seen: set[tuple[str, int | None]] = set()

    for record in raw.to_dict(orient="records"):
        title = _clean_text(record.get("MovieName"))
        if title is None:
            report.dropped_missing_title += 1
            continue

        year_value = _bounded_number(record.get("Year"), MIN_YEAR, max_year, report)
        year = None if year_value is None else int(round(year_value))

        key = (title.lower(), year)
        if key in seen:
            report.dropped_duplicates += 1
            logger.warning("Dropping duplicate movie: %s (%s)", title, year)
            continue
        seen.add(key)

        genres, genre_tokens = _parse_genres(record.get("Genre"))
        votes_value = _bounded_number(record.get("PeopleVote"), 0, math.inf, report)
        certificate = _clean_text(record.get("content_rating"))

        rows.append(
            {
                "title": title,
                "genres": genres,
                "genre_tokens": genre_tokens,
                "year": year,
                "rating": _bounded_number(record.get("Rating"), 0, 10, report),
                "votes": None if votes_value is None else int(round(votes_value)),
                "director": _clean_text(record.get("Director")),
                "actor": _clean_text(record.get("Actor")),
                "actor_rating": _bounded_number(record.get("Hero_Rating"), 0, 10, report),
                "rating_label": _clean_text(record.get("movie_rating")),
                "certificate": certificate.upper() if certificate else None,
            }
        )

    ids = _assign_ids([r["title"] for r in rows], [r["year"] for r in rows])
    for movie_id, row in zip(ids, rows):
        row["id"] = movie_id

    frame = pd.DataFrame(rows, columns=FRAME_COLUMNS)
    frame[_NUMERIC_COLUMNS] = frame[_NUMERIC_COLUMNS].astype("float64")

    movies = tuple(Movie(**row) for row in rows)
    id_to_pos = {movie.id: pos for pos, movie in enumerate(movies)}

    report.rows_kept = len(movies)
    report.missing_by_field = {
        "genres": sum(1 for r in rows if not r["genres"]),
        "year": sum(1 for r in rows if r["year"] is None),
        "rating": sum(1 for r in rows if r["rating"] is None),
        "votes": sum(1 for r in rows if r["votes"] is None),
        "director": sum(1 for r in rows if r["director"] is None),
        "actor": sum(1 for r in rows if r["actor"] is None),
    }

    if not movies:
        logger.warning("Dataset %s contains no usable rows", source)
    logger.info("Dataset loaded: %s", report.summary())
    return MovieDataset(frame=frame, movies=movies, report=report, id_to_pos=id_to_pos)


if __name__ == "__main__":
    # Quick smoke test:  python data_loader.py [optional\path\to\file.csv]
    configure_logging()
    try:
        dataset = load_dataset(sys.argv[1] if len(sys.argv) > 1 else None)
    except DatasetError as error:
        print(f"DATASET ERROR: {error}", file=sys.stderr)
        sys.exit(1)

    print("\n" + dataset.report.summary())
    print("missing values per field:", dataset.report.missing_by_field)
    genre_counts = Counter(g for tokens in dataset.frame["genre_tokens"] for g in tokens)
    print("genres:", dict(genre_counts.most_common()))
    print("\nfirst movies:")
    for movie in dataset.movies[:5]:
        print(f"  {movie.id:<28} {movie.title} ({movie.year}) rating={movie.rating} genres={movie.genres}")
    print("\nframe dtypes:")
    print(dataset.frame.dtypes.to_string())