# Validation cohort sensitivity

The MovieLens validation report has 14 returning users and 57 users with no positive history. Tower and popularity have the same NDCG@10 in the latter cohort (0.349453). Returning-user NDCG@10 is 0.064655 for tower and 0.055134 for popularity.

Use the existing cohort tool to reweight the two recorded cohort means. The tool includes the observed mix, checks that it reproduces the recorded macro mean, and accepts only validation inputs for this calculation.

```sh
python scripts/cohort_evidence.py --report reports/movielens/validation.json --candidate tower --returning-share 0.10 --returning-share 0.25 --returning-share 0.50
python -m pytest -q --noconftest tests/test_cohort_sensitivity.py
```

| Returning share | Tower NDCG@10 | Popularity NDCG@10 | Tower minus popularity |
| ---: | ---: | ---: | ---: |
| 10% | 0.320973 | 0.320021 | +0.000952 |
| 14/71 observed | 0.293296 | 0.291418 | +0.001877 |
| 25% | 0.278254 | 0.275873 | +0.002380 |
| 50% | 0.207054 | 0.202293 | +0.004761 |

This sensitivity analysis holds cohort performance fixed. It estimates the effect of changing the user mix under that assumption. It supplies no new confidence interval or expected production uplift. The original tower selection and its held-out loss remain recorded in the [case study](MODEL_SELECTION_CASE_STUDY.md). A new release candidate needs a new chronological evaluation window, matched per-user comparisons, and a serving test using a production-shaped workload.
