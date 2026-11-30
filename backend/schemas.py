"""Pydantic models that define the TamilFlix API contract.

These are the shapes the frontend receives. They deliberately use clean
snake_case names instead of the raw CSV column names (``MovieName``,
``Hero_Rating`` ...), so the CSV can change without breaking the API.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from config import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE

SortField = Literal["rating", "year", "votes", "title"]
SortOrder = Literal["asc", "desc"]
ReasonType = Literal["genre", "director", "actor", "rating", "era", "certificate"]

SCORE_EXPLANATION = (
    "The score is a weighted average of genre, director, lead-actor, rating and "
    "release-era similarity (plus a small movie-quality factor). 1.0 would mean "
    "identical on every signal. It is a relative ranking score, not a probability."
)


# --------------------------------------------------------------------------- #
# Core entity
# --------------------------------------------------------------------------- #
class Movie(BaseModel):
    """One movie. Fields that the dataset may not have are optional (None)."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(description="Stable URL-safe identifier", examples=["soorarai-pottru"])
    title: str
    genres: list[str] = Field(default_factory=list)
    year: int | None = Field(default=None, ge=1800, le=2200)
    rating: float | None = Field(default=None, ge=0, le=10, description="Audience rating out of 10")
    votes: int | None = Field(default=None, ge=0, description="Number of audience votes")
    director: str | None = None
    actor: str | None = Field(default=None, description="Lead actor")
    actor_rating: float | None = Field(
        default=None, ge=0, le=10, description="Rating of the lead actor (not of this movie)"
    )
    rating_label: str | None = Field(default=None, examples=["Excellent"])
    certificate: str | None = Field(default=None, examples=["UA"])

    # Filled from the TMDB cache in a later phase; None means "not available".
    poster_url: str | None = None
    backdrop_url: str | None = None
    overview: str | None = None
    trailer_url: str | None = None


# --------------------------------------------------------------------------- #
# Listing, searching and filtering
# --------------------------------------------------------------------------- #
def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


class MovieQuery(BaseModel):
    """Every filter, sort and paging option for ``GET /api/movies``.

    All supplied filters are combined with AND, so they narrow each other.
    """

    q: str | None = Field(default=None, max_length=100, description="Title search")
    genre: str | None = Field(default=None, max_length=50)
    director: str | None = Field(default=None, max_length=100)
    actor: str | None = Field(default=None, max_length=100)
    min_rating: float | None = Field(default=None, ge=0, le=10)
    max_rating: float | None = Field(default=None, ge=0, le=10)
    year_from: int | None = Field(default=None, ge=1800, le=2200)
    year_to: int | None = Field(default=None, ge=1800, le=2200)
    min_votes: int | None = Field(default=None, ge=0)
    sort: SortField = "rating"
    order: SortOrder = "desc"
    limit: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)
    offset: int = Field(default=0, ge=0)

    @field_validator("q", "genre", "director", "actor", mode="before")
    @classmethod
    def _strip_text(cls, value: object) -> object:
        return _blank_to_none(value)

    @model_validator(mode="after")
    def _check_ranges(self) -> "MovieQuery":
        if (
            self.min_rating is not None
            and self.max_rating is not None
            and self.min_rating > self.max_rating
        ):
            raise ValueError("min_rating cannot be greater than max_rating")
        if (
            self.year_from is not None
            and self.year_to is not None
            and self.year_from > self.year_to
        ):
            raise ValueError("year_from cannot be greater than year_to")
        return self


class MovieListResponse(BaseModel):
    items: list[Movie]
    total: int = Field(ge=0, description="Matches before paging")
    limit: int
    offset: int


class GenreCount(BaseModel):
    name: str
    count: int = Field(ge=0)


# --------------------------------------------------------------------------- #
# Recommendations
# --------------------------------------------------------------------------- #
class RecommendationReason(BaseModel):
    """One data-backed reason, e.g. type='director', label='Same director: Mani Ratnam'."""

    type: ReasonType
    label: str


class ScoreBreakdown(BaseModel):
    """The individual 0..1 signals behind a recommendation score."""

    genre: float = Field(ge=0, le=1)
    director: float = Field(ge=0, le=1)
    actor: float = Field(ge=0, le=1)
    rating: float = Field(ge=0, le=1)
    era: float = Field(ge=0, le=1)
    content: float = Field(ge=0, le=1, description="Weighted blend of the five signals")
    quality: float = Field(ge=0, le=1, description="Bayesian-adjusted rating, scaled 0..1")


class Recommendation(BaseModel):
    movie: Movie
    score: float = Field(ge=0, le=1, description="Final hybrid score, 0..1")
    breakdown: ScoreBreakdown
    reasons: list[RecommendationReason] = Field(default_factory=list)


class RecommendationResponse(BaseModel):
    selected: Movie
    recommendations: list[Recommendation]
    score_note: str = SCORE_EXPLANATION


# --------------------------------------------------------------------------- #
# Homepage, health and errors
# --------------------------------------------------------------------------- #
class HomeRow(BaseModel):
    slug: str = Field(examples=["top-rated"])
    title: str
    movies: list[Movie]


class HomeResponse(BaseModel):
    hero: Movie | None = None
    rows: list[HomeRow] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    movie_count: int = Field(ge=0)
    version: str


class ErrorResponse(BaseModel):
    detail: str
    code: str | None = None


__all__ = [
    "SCORE_EXPLANATION",
    "ErrorResponse",
    "GenreCount",
    "HealthResponse",
    "HomeResponse",
    "HomeRow",
    "Movie",
    "MovieListResponse",
    "MovieQuery",
    "Recommendation",
    "RecommendationReason",
    "RecommendationResponse",
    "ScoreBreakdown",
]