"""Content-based recommendation engine for TamilFlix.

Pipeline (all heavy work happens ONCE, in ``RecommendationEngine.__init__``):

1. Build five N x N similarity matrices (genre, director, actor, rating, era),
   each with values between 0 and 1.
2. Blend them into one "content" matrix using the weights from ``config.py``.
3. Compute a Bayesian "quality" prior for every movie.

Answering a request is then cheap:

4. final_score = content_weight * content + quality_weight * quality
5. Re-rank with MMR so the list is not ten near-identical movies.
6. Attach reasons that are checked against the real data.

Nothing here is hardcoded: every number comes from ``Settings``.

Memory note: five N x N float matrices are fine for a few thousand movies
(117 movies = a few hundred KB). Beyond ~10k movies, switch to sparse or
top-K neighbour lists.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections import Counter

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from config import Settings, configure_logging, get_settings
from data_loader import DatasetError, MovieDataset, load_dataset
from schemas import (
    Movie,
    Recommendation,
    RecommendationReason,
    RecommendationResponse,
    ScoreBreakdown,
)

logger = logging.getLogger("tamilflix.engine")

# Signals that describe "same kind of movie". At least one must match for a
# movie to be recommended (era/rating alone are too weak a reason).
_CATEGORICAL_SIGNALS = ("genre", "director", "actor")


class MovieNotFoundError(LookupError):
    """The requested movie id or title does not exist in the dataset."""


# --------------------------------------------------------------------------- #
# Similarity building blocks (pure functions, easy to test)
# --------------------------------------------------------------------------- #
def _identity(tokens: list[str]) -> list[str]:
    """TfidfVectorizer analyzer: our genres are already split into tokens."""
    return tokens


def _genre_similarity(token_lists: list[list[str]]) -> np.ndarray:
    """TF-IDF + cosine over genre tokens. Rare genres weigh more than common ones."""
    n = len(token_lists)
    if n == 0 or not any(token_lists):
        return np.zeros((n, n))
    vectorizer = TfidfVectorizer(analyzer=_identity)
    matrix = vectorizer.fit_transform(token_lists)  # rows are L2-normalised
    return cosine_similarity(matrix)  # movies without genres get 0 (zero vector)


def _equality_matrix(values: list[str | None]) -> np.ndarray:
    """1.0 where two movies share the same non-missing value, else 0.0."""
    codes = np.full(len(values), -1, dtype=np.int64)
    seen: dict[str, int] = {}
    for i, value in enumerate(values):
        if value is None:
            continue
        codes[i] = seen.setdefault(value.casefold(), len(seen))
    same = codes[:, None] == codes[None, :]
    both_known = (codes[:, None] >= 0) & (codes[None, :] >= 0)
    return (same & both_known).astype(np.float64)


def _decay_matrix(values: np.ndarray, scale: float) -> np.ndarray:
    """Linear similarity: 1 when equal, 0 when ``scale`` or more apart.

    If either value is missing (NaN) the similarity is 0.
    """
    diff = np.abs(values[:, None] - values[None, :])
    sim = np.clip(1.0 - diff / scale, 0.0, 1.0)
    return np.where(np.isnan(diff), 0.0, sim)


# --------------------------------------------------------------------------- #
# The engine
# --------------------------------------------------------------------------- #
class RecommendationEngine:
    """Precomputes similarity once, then recommends in milliseconds."""

    def __init__(
        self,
        dataset: MovieDataset | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._dataset = dataset if dataset is not None else load_dataset(self._settings.data_path)
        self._movies: tuple[Movie, ...] = self._dataset.movies

        frame = self._dataset.frame
        self._tokens: list[list[str]] = [list(t) for t in frame["genre_tokens"]]
        self._rating = frame["rating"].to_numpy(dtype=np.float64)
        self._votes = frame["votes"].to_numpy(dtype=np.float64)
        self._year = frame["year"].to_numpy(dtype=np.float64)

        self._signals = self._build_signals()
        self._content = self._blend_signals()
        self._quality = self._build_quality()
        self._lookup = self._build_lookup()
        self._certificate_share = self._build_certificate_share()

        logger.info("Recommendation engine ready: %d movies", len(self._movies))

    # ------------------------------------------------------------------ #
    # Precomputation
    # ------------------------------------------------------------------ #
    def _build_signals(self) -> dict[str, np.ndarray]:
        cfg = self._settings.ranking
        return {
            "genre": _genre_similarity(self._tokens),
            "director": _equality_matrix([m.director for m in self._movies]),
            "actor": _equality_matrix([m.actor for m in self._movies]),
            "rating": _decay_matrix(self._rating, cfg.rating_decay_points),
            "era": _decay_matrix(self._year, cfg.era_decay_years),
        }

    def _blend_signals(self) -> np.ndarray:
        weights = self._settings.weights.normalized()
        n = len(self._movies)
        content = np.zeros((n, n))
        for name, matrix in self._signals.items():
            content += getattr(weights, name) * matrix
        return np.clip(content, 0.0, 1.0)

    def _build_quality(self) -> np.ndarray:
        """Bayesian average of ratings, min-max scaled to 0..1.

        quality = v/(v+m) * R + m/(v+m) * C
        """
        n = len(self._movies)
        if n == 0:
            return np.zeros(0)

        rated = ~np.isnan(self._rating)
        has_votes = ~np.isnan(self._votes)
        mean_rating = float(self._rating[rated].mean()) if rated.any() else 0.0
        threshold = (
            float(np.quantile(self._votes[has_votes], self._settings.ranking.bayes_vote_percentile))
            if has_votes.any()
            else 0.0
        )

        rating = np.where(rated, self._rating, mean_rating)  # unrated -> catalog mean
        votes = np.where(has_votes, self._votes, 0.0)  # unknown votes -> no confidence
        denom = votes + threshold
        safe = np.where(denom > 0, denom, 1.0)
        bayes = np.where(
            denom > 0,
            (votes / safe) * rating + (threshold / safe) * mean_rating,
            mean_rating,
        )

        low, high = float(bayes.min()), float(bayes.max())
        if high - low < 1e-12:
            return np.full(n, 0.5)
        return (bayes - low) / (high - low)

    def _build_lookup(self) -> dict[str, str]:
        """Map lower-cased titles and ids to ids.

        A title shared by two movies (e.g. a remake) is ambiguous, so it only
        resolves through its unique id such as 'billa-1980'.
        """
        title_counts = Counter(m.title.casefold() for m in self._movies)
        lookup: dict[str, str] = {}
        for movie in self._movies:
            key = movie.title.casefold()
            if title_counts[key] == 1:
                lookup[key] = movie.id
        for movie in self._movies:
            lookup[movie.id.casefold()] = movie.id
        return lookup

    def _build_certificate_share(self) -> dict[str, float]:
        """Fraction of the catalog that has each certificate (e.g. UA -> 0.72)."""
        counts = Counter(m.certificate for m in self._movies if m.certificate)
        total = len(self._movies)
        return {cert: count / total for cert, count in counts.items()}

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def __len__(self) -> int:
        return len(self._movies)

    def resolve(self, movie: str) -> str | None:
        """Turn a movie id OR title (any capitalisation) into a movie id."""
        key = (movie or "").strip().casefold()
        return self._lookup.get(key) if key else None

    def recommend(self, movie: str, n: int | None = None) -> RecommendationResponse:
        """Recommend ``n`` movies similar to ``movie`` (an id or a title).

        Raises ``MovieNotFoundError`` for unknown movies and ``ValueError`` if
        ``n < 1``. ``n`` is capped at ``discovery.max_recommendations``.
        """
        movie_id = self.resolve(movie)
        pos = None if movie_id is None else self._dataset.position_of(movie_id)
        if pos is None:
            raise MovieNotFoundError(f"Movie not found: {movie!r}")

        count = self._clamp_n(n)
        relevance = self._relevance(pos)
        chosen = self._select_diverse(pos, relevance, count)
        # MMR decides WHICH movies are picked; show them best-score-first.
        chosen.sort(key=lambda j: -relevance[j])

        recommendations = [self._build_recommendation(pos, j, relevance) for j in chosen]
        return RecommendationResponse(
            selected=self._movies[pos],
            recommendations=recommendations,
        )

    # ------------------------------------------------------------------ #
    # Ranking
    # ------------------------------------------------------------------ #
    def _clamp_n(self, n: int | None) -> int:
        limits = self._settings.discovery
        if n is None:
            return limits.default_recommendations
        if n < 1:
            raise ValueError("n must be at least 1")
        return min(int(n), limits.max_recommendations)

    def _relevance(self, pos: int) -> np.ndarray:
        """Hybrid score of every movie relative to movie ``pos`` (0..1)."""
        content_w, quality_w = self._settings.ranking.blend()
        return content_w * self._content[pos] + quality_w * self._quality

    def _select_diverse(self, pos: int, relevance: np.ndarray, count: int) -> list[int]:
        """Greedy MMR selection. Deterministic: ties go to the earlier row."""
        eligible = np.zeros(len(self._movies), dtype=bool)
        categorical = np.max([self._signals[k][pos] for k in _CATEGORICAL_SIGNALS], axis=0)
        eligible[:] = categorical > 0
        eligible[pos] = False
        if eligible.sum() < count:  # too few shared-attribute movies: relax the rule
            eligible = self._content[pos] > 0
            eligible[pos] = False

        candidates = np.flatnonzero(eligible)
        if candidates.size == 0:
            return []
        # Stable sort -> equal scores keep dataset order -> reproducible results.
        candidates = candidates[np.argsort(-relevance[candidates], kind="stable")]

        lam = self._settings.ranking.mmr_lambda
        rel = relevance[candidates]
        max_sim_to_chosen = np.zeros(candidates.size)
        taken = np.zeros(candidates.size, dtype=bool)
        chosen: list[int] = []

        for _ in range(min(count, candidates.size)):
            mmr = lam * rel - (1.0 - lam) * max_sim_to_chosen
            mmr[taken] = -np.inf
            k = int(np.argmax(mmr))  # first maximum wins
            taken[k] = True
            chosen.append(int(candidates[k]))
            # How similar is every candidate to the movie we just picked?
            max_sim_to_chosen = np.maximum(max_sim_to_chosen, self._content[candidates[k], candidates])
        return chosen

    # ------------------------------------------------------------------ #
    # Output building
    # ------------------------------------------------------------------ #
    def _build_recommendation(self, pos: int, other: int, relevance: np.ndarray) -> Recommendation:
        def unit(value: float) -> float:
            return round(float(np.clip(value, 0.0, 1.0)), 4)

        breakdown = ScoreBreakdown(
            genre=unit(self._signals["genre"][pos, other]),
            director=unit(self._signals["director"][pos, other]),
            actor=unit(self._signals["actor"][pos, other]),
            rating=unit(self._signals["rating"][pos, other]),
            era=unit(self._signals["era"][pos, other]),
            content=unit(self._content[pos, other]),
            quality=unit(self._quality[other]),
        )
        return Recommendation(
            movie=self._movies[other],
            score=unit(relevance[other]),
            breakdown=breakdown,
            reasons=self._reasons(pos, other),
        )

    def _reasons(self, pos: int, other: int) -> list[RecommendationReason]:
        """Reasons are only added when the data really supports them."""
        cfg = self._settings.ranking
        a, b = self._movies[pos], self._movies[other]
        reasons: list[RecommendationReason] = []

        if self._signals["director"][pos, other] > 0 and b.director:
            reasons.append(RecommendationReason(type="director", label=f"Same director: {b.director}"))

        if self._signals["actor"][pos, other] > 0 and b.actor:
            reasons.append(RecommendationReason(type="actor", label=f"Same lead actor: {b.actor}"))

        selected_tokens = set(self._tokens[pos])
        shared = [t for t in self._tokens[other] if t in selected_tokens]
        if shared:
            reasons.append(RecommendationReason(type="genre", label=f"Shared genres: {', '.join(shared)}"))

        ra, rb = self._rating[pos], self._rating[other]
        if not (np.isnan(ra) or np.isnan(rb)) and abs(ra - rb) <= cfg.rating_reason_margin:
            reasons.append(
                RecommendationReason(type="rating", label=f"Similar audience rating ({ra:g} vs {rb:g})")
            )

        ya, yb = self._year[pos], self._year[other]
        if not (np.isnan(ya) or np.isnan(yb)):
            gap = int(abs(ya - yb))
            if gap == 0:
                reasons.append(RecommendationReason(type="era", label=f"Released the same year ({int(ya)})"))
            elif gap <= cfg.era_reason_years:
                word = "year" if gap == 1 else "years"
                reasons.append(
                    RecommendationReason(
                        type="era", label=f"Released {gap} {word} apart ({int(ya)} and {int(yb)})"
                    )
                )

        # A shared certificate is only a useful reason when it is uncommon.
        if (
            a.certificate
            and b.certificate
            and a.certificate == b.certificate
            and self._certificate_share.get(b.certificate, 1.0) <= cfg.certificate_reason_max_share
        ):
            reasons.append(RecommendationReason(type="certificate", label=f"Same certificate: {b.certificate}"))

        return reasons


# --------------------------------------------------------------------------- #
# Command-line smoke test:
#   py engine.py "Movie Title" -n 10
#   py engine.py --check
# --------------------------------------------------------------------------- #
def _print_result(response: RecommendationResponse) -> None:
    sel = response.selected
    print(f"\nSelected: {sel.title} ({sel.year}) rating={sel.rating} genres={sel.genres}")
    print(f"          director={sel.director} | actor={sel.actor}\n")
    for rank, rec in enumerate(response.recommendations, start=1):
        m = rec.movie
        b = rec.breakdown
        print(f"{rank:>2}. {m.title} ({m.year})  score={rec.score:.3f}  rating={m.rating}  genres={m.genres}")
        print(
            f"    genre={b.genre:.2f} director={b.director:.2f} actor={b.actor:.2f} "
            f"rating={b.rating:.2f} era={b.era:.2f} | content={b.content:.2f} quality={b.quality:.2f}"
        )
        for reason in rec.reasons:
            print(f"      - [{reason.type}] {reason.label}")


def _self_check(engine: RecommendationEngine) -> bool:
    """Run invariant checks for every movie in the dataset."""
    problems: list[str] = []
    for movie in engine._movies:
        first = engine.recommend(movie.id, 10)
        second = engine.recommend(movie.id, 10)
        ids = [r.movie.id for r in first.recommendations]
        if movie.id in ids:
            problems.append(f"{movie.id}: recommends itself")
        if len(ids) != len(set(ids)):
            problems.append(f"{movie.id}: duplicate recommendations")
        if ids != [r.movie.id for r in second.recommendations]:
            problems.append(f"{movie.id}: not deterministic")
        if len(ids) < 10:
            problems.append(f"{movie.id}: only {len(ids)} recommendations")
        if any(not r.reasons for r in first.recommendations):
            problems.append(f"{movie.id}: a recommendation has no reasons")
    try:
        engine.recommend("this movie does not exist")
        problems.append("unknown movie did not raise MovieNotFoundError")
    except MovieNotFoundError:
        pass

    if problems:
        print(f"CHECK FAILED ({len(problems)} problems):")
        for p in problems[:20]:
            print("  -", p)
        return False
    print(f"CHECK PASSED for {len(engine)} movies (no self, no duplicates, deterministic, reasons present)")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="TamilFlix recommendation engine smoke test")
    parser.add_argument("movie", nargs="?", help="movie title or id")
    parser.add_argument("-n", type=int, default=None, help="number of recommendations")
    parser.add_argument("--check", action="store_true", help="run invariant checks on every movie")
    args = parser.parse_args()

    configure_logging()
    try:
        engine = RecommendationEngine()
    except DatasetError as error:
        print(f"DATASET ERROR: {error}", file=sys.stderr)
        return 1

    if args.check:
        return 0 if _self_check(engine) else 1
    if not args.movie:
        parser.error("give a movie title, or use --check")
    try:
        _print_result(engine.recommend(args.movie, args.n))
    except MovieNotFoundError as error:
        print(f"NOT FOUND: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())