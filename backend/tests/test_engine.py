"""Tests for the recommendation engine.

Run from the backend folder:  py -m pytest -v
"""

from __future__ import annotations

import numpy as np
import pytest

from engine import MovieNotFoundError, RecommendationEngine, _decay_matrix, _equality_matrix


@pytest.fixture(scope="module")
def engine() -> RecommendationEngine:
    """Build the engine once and share it across all tests (it is read-only)."""
    return RecommendationEngine()


# --------------------------------------------------------------------------- #
# Pure building blocks
# --------------------------------------------------------------------------- #
def test_equality_matrix_matches_case_insensitively_and_ignores_missing():
    m = _equality_matrix(["Suriya", "suriya", None, "Vijay"])
    assert m[0, 1] == 1.0  # same actor, different capitalisation
    assert m[0, 3] == 0.0  # different actors
    assert m[2, 2] == 0.0  # a missing value never matches, not even itself
    assert m[0, 2] == 0.0


def test_decay_matrix_is_linear_and_handles_missing():
    m = _decay_matrix(np.array([8.0, 8.5, np.nan]), scale=3.0)
    assert m[0, 0] == 1.0
    assert m[0, 1] == pytest.approx(1 - 0.5 / 3.0)
    assert m[0, 2] == 0.0  # NaN -> no similarity
    far = _decay_matrix(np.array([1.0, 9.0]), scale=3.0)
    assert far[0, 1] == 0.0  # beyond the scale it is floored at 0


# --------------------------------------------------------------------------- #
# Looking movies up
# --------------------------------------------------------------------------- #
def test_resolve_accepts_titles_and_ids_in_any_case(engine):
    assert engine.resolve("  SOORARAI pottru ") == "soorarai-pottru"
    assert engine.resolve("soorarai-pottru") == "soorarai-pottru"
    assert engine.resolve("") is None
    assert engine.resolve("no such movie") is None


def test_unknown_movie_raises(engine):
    with pytest.raises(MovieNotFoundError):
        engine.recommend("this movie does not exist")


def test_invalid_n_raises(engine):
    with pytest.raises(ValueError):
        engine.recommend("Vikram", 0)


# --------------------------------------------------------------------------- #
# Result invariants, checked for EVERY movie in the dataset
# --------------------------------------------------------------------------- #
def test_invariants_for_every_movie(engine):
    for movie in engine._movies:
        first = engine.recommend(movie.id, 10)
        second = engine.recommend(movie.id, 10)
        ids = [r.movie.id for r in first.recommendations]
        scores = [r.score for r in first.recommendations]

        assert movie.id not in ids, f"{movie.id} recommends itself"
        assert len(ids) == len(set(ids)), f"{movie.id} has duplicates"
        assert len(ids) == 10, f"{movie.id} returned {len(ids)}"
        assert ids == [r.movie.id for r in second.recommendations], f"{movie.id} not deterministic"
        assert scores == sorted(scores, reverse=True), f"{movie.id} not sorted by score"
        assert all(0.0 <= s <= 1.0 for s in scores)
        assert all(r.reasons for r in first.recommendations), f"{movie.id} has a reason-less result"


def test_n_is_capped_and_defaults_apply(engine):
    limits = engine._settings.discovery
    assert len(engine.recommend("Vikram", 500).recommendations) == limits.max_recommendations
    assert len(engine.recommend("Vikram").recommendations) == limits.default_recommendations
    assert len(engine.recommend("Vikram", 3).recommendations) == 3


def test_smaller_n_is_a_prefix_of_larger_n_by_membership(engine):
    """MMR is greedy, so the 3 picked for n=3 are all inside the n=10 list."""
    small = {r.movie.id for r in engine.recommend("Vikram", 3).recommendations}
    large = {r.movie.id for r in engine.recommend("Vikram", 10).recommendations}
    assert small <= large


# --------------------------------------------------------------------------- #
# Explanations must be true
# --------------------------------------------------------------------------- #
def test_reasons_are_backed_by_real_data(engine):
    cfg = engine._settings.ranking
    for movie in engine._movies:
        response = engine.recommend(movie.id, 10)
        sel = response.selected
        for rec in response.recommendations:
            other = rec.movie
            for reason in rec.reasons:
                if reason.type == "actor":
                    assert sel.actor and sel.actor.casefold() == (other.actor or "").casefold()
                elif reason.type == "director":
                    assert sel.director and sel.director.casefold() == (other.director or "").casefold()
                elif reason.type == "genre":
                    assert set(engine._tokens[engine._dataset.position_of(sel.id)]) & set(
                        engine._tokens[engine._dataset.position_of(other.id)]
                    )
                elif reason.type == "rating":
                    assert abs(sel.rating - other.rating) <= cfg.rating_reason_margin
                elif reason.type == "era":
                    assert abs(sel.year - other.year) <= cfg.era_reason_years
                elif reason.type == "certificate":
                    assert sel.certificate == other.certificate


def test_common_certificates_are_not_used_as_a_reason(engine):
    cfg = engine._settings.ranking
    for movie in engine._movies:
        for rec in engine.recommend(movie.id, 10).recommendations:
            for reason in rec.reasons:
                if reason.type == "certificate":
                    share = engine._certificate_share[rec.movie.certificate]
                    assert share <= cfg.certificate_reason_max_share


def test_known_example_soorarai_pottru(engine):
    """Jai Bhim shares lead actor Suriya, so that reason must be present."""
    response = engine.recommend("Soorarai Pottru", 10)
    by_id = {r.movie.id: r for r in response.recommendations}
    assert "jai-bhim" in by_id
    assert any(r.type == "actor" for r in by_id["jai-bhim"].reasons)