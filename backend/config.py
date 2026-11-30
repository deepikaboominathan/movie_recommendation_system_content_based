
"""Central configuration for the TamilFlix backend.

Everything that might reasonably change lives here: file paths, CORS origins,
recommendation weights and discovery thresholds. Other modules call
``get_settings()`` instead of hardcoding values.

Values can be overridden with environment variables or with a
``backend/.env`` file (see ``.env.example``). No extra packages are needed.
"""

from __future__ import annotations

import logging
import math
import os
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Pagination limits are shared by the API schemas and the routes.
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

_VALID_LOG_LEVELS = ("CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG")


class ConfigError(ValueError):
    """Raised when a configuration value is invalid."""


# --------------------------------------------------------------------------- #
# Validation helper
# --------------------------------------------------------------------------- #
def _check(
    name: str,
    value: float,
    low: float | None = None,
    high: float | None = None,
    low_exclusive: bool = False,
) -> None:
    if not math.isfinite(value):
        raise ConfigError(f"{name} must be a finite number, got {value!r}")

    if low is not None and (value <= low if low_exclusive else value < low):
        op = ">" if low_exclusive else ">="
        raise ConfigError(f"{name} must be {op} {low}, got {value}")

    if high is not None and value > high:
        raise ConfigError(f"{name} must be <= {high}, got {value}")


# --------------------------------------------------------------------------- #
# Recommendation settings
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class SimilarityWeights:
    """How much each signal matters when two movies are compared.

    Each signal is first turned into a 0..1 similarity, then combined as a
    weighted average. The weights are relative: only their proportions matter,
    ``normalized()`` rescales them to add up to 1.
    """

    genre: float = 0.40
    director: float = 0.20
    actor: float = 0.20
    rating: float = 0.10
    era: float = 0.10

    def __post_init__(self) -> None:
        values = asdict(self)

        for name, value in values.items():
            _check(f"similarity weight '{name}'", value, low=0)

        if sum(values.values()) <= 0:
            raise ConfigError(
                "At least one similarity weight must be greater than 0"
            )

    def normalized(self) -> "SimilarityWeights":
        values = asdict(self)
        total = sum(values.values())

        return SimilarityWeights(
            **{k: v / total for k, v in values.items()}
        )


@dataclass(frozen=True)
class RankingConfig:
    """Settings for the hybrid score and the diversity re-ranking."""

    # Final recommendation score weights
    content_weight: float = 0.85
    quality_weight: float = 0.15

    # MMR trade-off: 1.0 = pure relevance, 0.0 = pure variety
    mmr_lambda: float = 0.70

    # Bayesian rating adjustment
    bayes_vote_percentile: float = 0.50

    # Similarity decay settings
    rating_decay_points: float = 3.0
    era_decay_years: float = 30.0

    # Explanation thresholds
    rating_reason_margin: float = 0.5
    era_reason_years: int = 5

    # Certificate explanation threshold
    certificate_reason_max_share: float = 0.30

    def __post_init__(self) -> None:
        _check("content_weight", self.content_weight, low=0)
        _check("quality_weight", self.quality_weight, low=0)

        if self.content_weight + self.quality_weight <= 0:
            raise ConfigError(
                "content_weight and quality_weight cannot both be 0"
            )

        _check("mmr_lambda", self.mmr_lambda, low=0, high=1)

        _check(
            "bayes_vote_percentile",
            self.bayes_vote_percentile,
            low=0,
            high=1,
        )

        _check(
            "rating_decay_points",
            self.rating_decay_points,
            low=0,
            low_exclusive=True,
        )

        _check(
            "era_decay_years",
            self.era_decay_years,
            low=0,
            low_exclusive=True,
        )

        _check(
            "rating_reason_margin",
            self.rating_reason_margin,
            low=0,
            low_exclusive=True,
        )

        _check(
            "era_reason_years",
            self.era_reason_years,
            low=0,
            low_exclusive=True,
        )

        _check(
            "certificate_reason_max_share",
            self.certificate_reason_max_share,
            low=0,
            high=1,
        )

    def blend(self) -> tuple[float, float]:
        """Return (content, quality) rescaled so they add up to 1."""
        total = self.content_weight + self.quality_weight

        return (
            self.content_weight / total,
            self.quality_weight / total,
        )


@dataclass(frozen=True)
class DiscoveryConfig:
    """Rules for the homepage rows and recommendation counts."""

    hidden_gem_min_rating: float = 7.5
    hidden_gem_vote_percentile: float = 0.50
    recent_years_window: int = 3
    home_row_size: int = 20
    default_recommendations: int = 10
    max_recommendations: int = 20

    def __post_init__(self) -> None:
        _check(
            "hidden_gem_min_rating",
            self.hidden_gem_min_rating,
            low=0,
            high=10,
        )

        _check(
            "hidden_gem_vote_percentile",
            self.hidden_gem_vote_percentile,
            low=0,
            high=1,
        )

        _check(
            "recent_years_window",
            self.recent_years_window,
            low=0,
            low_exclusive=True,
        )

        _check(
            "home_row_size",
            self.home_row_size,
            low=0,
            low_exclusive=True,
        )

        _check(
            "default_recommendations",
            self.default_recommendations,
            low=0,
            low_exclusive=True,
        )

        _check(
            "max_recommendations",
            self.max_recommendations,
            low=0,
            low_exclusive=True,
        )

        if self.default_recommendations > self.max_recommendations:
            raise ConfigError(
                "default_recommendations cannot exceed max_recommendations"
            )


# --------------------------------------------------------------------------- #
# Top-level settings
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Settings:
    app_name: str = "TamilFlix API"
    version: str = "2.0.0"
    data_path: Path = BASE_DIR / "data" / "tamil_movies_dataset.csv"
    tmdb_cache_path: Path = BASE_DIR / "data" / "tmdb_cache.json"

    # repr=False so the key never appears if someone prints the settings.
    tmdb_api_key: str | None = field(default=None, repr=False)

    cors_origins: tuple[str, ...] = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    )

    log_level: str = "INFO"
    weights: SimilarityWeights = field(default_factory=SimilarityWeights)
    ranking: RankingConfig = field(default_factory=RankingConfig)
    discovery: DiscoveryConfig = field(default_factory=DiscoveryConfig)

    def summary(self) -> dict:
        """A printable, secret-free view of the settings."""
        return {
            "app_name": self.app_name,
            "version": self.version,
            "data_path": str(self.data_path),
            "tmdb_cache_path": str(self.tmdb_cache_path),
            "tmdb_api_key_set": bool(self.tmdb_api_key),
            "cors_origins": list(self.cors_origins),
            "log_level": self.log_level,
            "weights": asdict(self.weights),
            "weights_normalized": asdict(self.weights.normalized()),
            "ranking": asdict(self.ranking),
            "discovery": asdict(self.discovery),
        }


# --------------------------------------------------------------------------- #
# Reading the environment
# --------------------------------------------------------------------------- #
def _load_dotenv(path: Path) -> None:
    """Minimal .env reader: KEY=VALUE lines, '#' comments.

    Variables already set in the real environment win over the file.
    """
    if not path.is_file():
        return

    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'\"")

        if key and key not in os.environ:
            os.environ[key] = value


def _env_str(name: str) -> str | None:
    value = os.environ.get(name)

    if value is None or not value.strip():
        return None

    return value.strip()


def _env_float(name: str, default: float) -> float:
    raw = _env_str(name)

    if raw is None:
        return default

    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(
            f"{name} must be a number, got {raw!r}"
        ) from exc


def _env_path(name: str, default: Path) -> Path:
    raw = _env_str(name)

    if raw is None:
        return default

    path = Path(raw).expanduser()

    return path if path.is_absolute() else BASE_DIR / path


def _env_list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = _env_str(name)

    if raw is None:
        return default

    items = tuple(
        item.strip().rstrip("/")
        for item in raw.split(",")
        if item.strip()
    )

    return items or default


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Build the settings once and reuse them (cached)."""
    _load_dotenv(BASE_DIR / ".env")

    defaults = Settings()

    log_level = (
        _env_str("TAMILFLIX_LOG_LEVEL") or defaults.log_level
    ).upper()

    if log_level not in _VALID_LOG_LEVELS:
        raise ConfigError(
            f"TAMILFLIX_LOG_LEVEL must be one of "
            f"{', '.join(_VALID_LOG_LEVELS)}, got {log_level!r}"
        )

    weights = SimilarityWeights(
        genre=_env_float("TAMILFLIX_W_GENRE", defaults.weights.genre),
        director=_env_float(
            "TAMILFLIX_W_DIRECTOR", defaults.weights.director
        ),
        actor=_env_float("TAMILFLIX_W_ACTOR", defaults.weights.actor),
        rating=_env_float("TAMILFLIX_W_RATING", defaults.weights.rating),
        era=_env_float("TAMILFLIX_W_ERA", defaults.weights.era),
    )

    ranking = RankingConfig(
        content_weight=_env_float(
            "TAMILFLIX_CONTENT_WEIGHT",
            defaults.ranking.content_weight,
        ),
        quality_weight=_env_float(
            "TAMILFLIX_QUALITY_WEIGHT",
            defaults.ranking.quality_weight,
        ),
        mmr_lambda=_env_float(
            "TAMILFLIX_MMR_LAMBDA",
            defaults.ranking.mmr_lambda,
        ),
    )

    return Settings(
        data_path=_env_path(
            "TAMILFLIX_DATA_PATH", defaults.data_path
        ),
        tmdb_cache_path=_env_path(
            "TAMILFLIX_TMDB_CACHE", defaults.tmdb_cache_path
        ),
        tmdb_api_key=_env_str("TMDB_API_KEY"),
        cors_origins=_env_list(
            "TAMILFLIX_CORS_ORIGINS", defaults.cors_origins
        ),
        log_level=log_level,
        weights=weights,
        ranking=ranking,
    )


def configure_logging(level: str | None = None) -> None:
    """Set up readable console logging (does nothing if already configured)."""
    level_name = (level or get_settings().log_level).upper()

    logging.basicConfig(
        level=getattr(logging, level_name, logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )


if __name__ == "__main__":
    import json

    print(json.dumps(get_settings().summary(), indent=2))
