---
name: metric-question
description: Answer a business question about venues, orders, sales, payments or reservations using only the metrics defined in the data dictionary. Use for questions like "what was AOV in Spain last month?" or "which venue type has the highest no-show rate?".
---

# Answer a metric question

1. **Find the metric.** Open `data_dictionary/metrics.yml` and match the question to a metric key.
   - If no metric fits, do NOT improvise a formula. Say which metric is missing, propose a definition
     (label, definition, sql, source, caveats) as a YAML snippet, and ask before adding it.
2. **Check the data is trustworthy.** Read `reports/data_quality.md`. If any `error` check is FAIL,
   stop and report it instead of answering.
3. **Query it** with the shared helper so the definition is always the dictionary's:
   ```bash
   python analysis/metrics.py <metric> --by <column ...> --where "<sql filter>"
   ```
   Columns available for `--by` / `--where`: any column of the metric's source table
   (see `DATA_DICTIONARY.md`), plus venue attributes `country, city, venue_type, plan, seats`.
   Dates: `business_date` (fct_venue_day) or `booked_date` (stg_reservations).
4. **Answer in this shape:**
   - The number(s), rounded sensibly, with the unit.
   - One line quoting the metric definition used.
   - Any caveat from the dictionary that applies.
   - The exact command you ran, so a human can reproduce it.
5. **If this question is likely to be asked again**, suggest turning it into a dashboard panel
   in `analysis/dashboard.py` or a saved command in the README.
