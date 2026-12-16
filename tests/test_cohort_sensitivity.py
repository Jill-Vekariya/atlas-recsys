from copy import deepcopy

import pytest

from scripts.cohort_evidence import cohort_sensitivity


@pytest.fixture
def summary():
    return {
        "split": "validation",
        "total_users": 10,
        "returning_users": 2,
        "new_users": 8,
        "models": {
            "popularity": {
                "new_user_ndcg_at_10": 0.5,
                "returning_ndcg_at_10": 0.2,
                "overall_ndcg_at_10": 0.44,
            },
            "tower": {
                "new_user_ndcg_at_10": 0.5,
                "returning_ndcg_at_10": 0.3,
                "overall_ndcg_at_10": 0.46,
            },
        },
    }


def test_adds_observed_mix_and_reweights_candidate_and_baseline(summary):
    original = deepcopy(summary)
    rows = cohort_sensitivity(summary, "tower", [0.5, 0, 0.5])["rows"]
    assert [row["returning_user_share"] for row in rows] == [0, 0.2, 0.5]
    assert [row["is_observed_mix"] for row in rows] == [False, True, False]
    assert [row["candidate_minus_popularity"] for row in rows] == pytest.approx([0, 0.02, 0.05])
    assert rows[1]["candidate_ndcg_at_10"] == pytest.approx(0.46)
    assert rows[1]["popularity_ndcg_at_10"] == pytest.approx(0.44)
    assert summary == original


def test_test_split_cannot_drive_sensitivity(summary):
    with pytest.raises(ValueError, match="validation"):
        cohort_sensitivity({**summary, "split": "test"}, "tower", [0.5])


@pytest.mark.parametrize("share", [-0.01, 1.01, float("nan"), float("inf"), True])
def test_invalid_shares_are_rejected(summary, share):
    with pytest.raises(ValueError, match="returning-user shares"):
        cohort_sensitivity(summary, "tower", [share])


def test_absent_cohort_cannot_be_imputed(summary):
    with pytest.raises(ValueError, match="Both cohorts"):
        cohort_sensitivity({**summary, "returning_users": 0}, "tower", [0.5])


def test_inconsistent_macro_mean_is_rejected(summary):
    summary["models"]["tower"]["overall_ndcg_at_10"] = 0.6
    with pytest.raises(ValueError, match="does not reproduce"):
        cohort_sensitivity(summary, "tower", [0.5])
