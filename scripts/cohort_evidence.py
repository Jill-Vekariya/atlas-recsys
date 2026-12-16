"""Read-only diagnosis of recorded cohort results; no new training or test-based selection."""

import argparse
import json
import math
from pathlib import Path


def summarize(report):
    if report.get("split") not in ("validation", "test"):
        raise ValueError("A validation or test report is required")
    rows = report["results"]
    if "popularity" not in rows:
        raise ValueError("Popularity comparison is required")
    n = report["population"]["sampled_users"]
    returning = rows["popularity"]["returning_users"]
    if not 0 <= returning <= n:
        raise ValueError("Invalid returning-user cohort")
    cohorts = {}
    for name, metric in rows.items():
        if metric["returning_users"] != returning:
            raise ValueError("Inconsistent user cohorts across algorithms")
        cohorts[name] = {
            "overall_ndcg_at_10": metric["ndcg_at_10"],
            "returning_ndcg_at_10": metric["returning_ndcg_at_10"],
            "new_user_ndcg_at_10": metric["new_user_ndcg_at_10"],
            "controlled_cold_recall_at_100": metric["controlled_cold_recall_at_100"],
            "cold_target_users": metric["cold_evaluation_users"],
            "fallback_rate": metric["fallback_rate"],
            "returning_minus_popularity_ndcg_at_10": (
                metric["returning_ndcg_at_10"] - rows["popularity"]["returning_ndcg_at_10"]
                if metric["returning_ndcg_at_10"] is not None
                and rows["popularity"]["returning_ndcg_at_10"] is not None
                else None
            ),
        }
    return {
        "source": report["source"],
        "split": report["split"],
        "total_users": n,
        "returning_users": returning,
        "new_users": n - returning,
        "models": cohorts,
        "recorded_paired_comparisons": report.get("paired_comparisons", {}),
        "limitations": (
            "Aggregated historical results only; no new experiment, new confidence interval, "
            "statistical significance test, retraining, or model selection. "
            "The original user-level results are needed for new paired subgroup uncertainty."
        ),
    }


def _unit_interval(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1


def cohort_sensitivity(summary, candidate, returning_shares):
    """Reweight recorded validation cohort means at specified user mixes."""
    if summary["split"] != "validation":
        raise ValueError("Cohort sensitivity requires a validation report")
    if candidate == "popularity" or candidate not in summary["models"]:
        raise ValueError("Choose a recorded candidate other than popularity")
    if summary["returning_users"] <= 0 or summary["new_users"] <= 0:
        raise ValueError("Both cohorts must contain evaluated users")
    shares = list(returning_shares)
    if not shares or not all(_unit_interval(share) for share in shares):
        raise ValueError("Provide finite returning-user shares from 0 to 1")

    observed_share = summary["returning_users"] / summary["total_users"]

    def mixture(result, share):
        return share * result["returning_ndcg_at_10"] + (1 - share) * result["new_user_ndcg_at_10"]

    chosen = summary["models"][candidate]
    baseline = summary["models"]["popularity"]
    for result in (chosen, baseline):
        score_keys = ("returning_ndcg_at_10", "new_user_ndcg_at_10", "overall_ndcg_at_10")
        if not all(_unit_interval(result[key]) for key in score_keys):
            raise ValueError("Both cohort means and overall NDCG@10 must be recorded and finite")
        observed_score = mixture(result, observed_share)
        if not math.isclose(observed_score, result["overall_ndcg_at_10"], rel_tol=0, abs_tol=1e-9):
            raise ValueError("The observed cohort mix does not reproduce the recorded overall mean")

    rows = []
    for share in sorted(set(shares) | {observed_share}):
        candidate_score = mixture(chosen, share)
        baseline_score = mixture(baseline, share)
        rows.append(
            {
                "returning_user_share": share,
                "is_observed_mix": share == observed_share,
                "candidate_ndcg_at_10": candidate_score,
                "popularity_ndcg_at_10": baseline_score,
                "candidate_minus_popularity": candidate_score - baseline_score,
            }
        )
    return {
        "candidate": candidate,
        "metric": "macro NDCG@10",
        "rows": rows,
        "scope": "Descriptive validation reweighting with fixed cohort means and no new selection.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--candidate", help="Validation model to compare with popularity")
    parser.add_argument(
        "--returning-share",
        action="append",
        type=float,
        help="Scenario fraction from 0 to 1, repeatable. Also report the observed mix.",
    )
    args = parser.parse_args()
    if bool(args.candidate) != bool(args.returning_share):
        parser.error("--candidate and --returning-share must be supplied together")
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        result = summarize(report)
        if args.candidate:
            sensitivity = cohort_sensitivity(result, args.candidate, args.returning_share)
            result["cohort_sensitivity"] = sensitivity
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
