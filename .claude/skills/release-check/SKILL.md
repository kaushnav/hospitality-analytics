---
name: release-check
description: Decide whether a feature release is safe using a pre-registered set of success metrics and guardrails. Use when asked "did feature X work?", "is it safe to roll out X?" or to set up success metrics for a new release.
---

# Run a release check

1. **Write the spec before looking at results.** Copy `release_checks/qr_table_ordering.yml` to
   `release_checks/<feature>.yml` and fill in: the group column (rollout vs holdout), launch date,
   pre and post periods, success metrics and guardrails with tolerances.
   Every metric must exist in `data_dictionary/metrics.yml`; if one is missing, propose it first
   (see the metric-question skill).
2. **Run it:** `python analysis/release_check.py release_checks/<feature>.yml`
3. **Read `reports/release_check_<feature>.md`** and report:
   - The decision line, word for word.
   - Each guardrail that is BREACH or WATCH, with its effect and confidence interval.
   - A look at the trend charts: did the groups move together before launch? If not, say the
     comparison is weaker and why.
4. Never change tolerances or metrics after seeing the results. If they were wrong, say so and
   propose a new spec for the next check.
