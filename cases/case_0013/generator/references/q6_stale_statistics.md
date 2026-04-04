# Research Notes: stale_statistics

Relevant sources:

- Baseline query text for TPC-H Q6. Source: [/tmp/adv_sql_role_views_case_0007/generator/baselines/tpch_sf0_1_pg/queries/q6.sql](/tmp/adv_sql_role_views_case_0007/generator/baselines/tpch_sf0_1_pg/queries/q6.sql)
- Baseline healthy access path for the Q6 filter. Source: [/tmp/adv_sql_role_views_case_0007/generator/baselines/tpch_sf0_1_pg/sql/indexes.sql](/tmp/adv_sql_role_views_case_0007/generator/baselines/tpch_sf0_1_pg/sql/indexes.sql)
- Baseline prepare script runs `ANALYZE` after loading the TPC-H tables, so any later bulk data change leaves planner statistics stale until the next analyze. Source: [/tmp/adv_sql_role_views_case_0007/generator/baselines/tpch_sf0_1_pg/prepare.py](/tmp/adv_sql_role_views_case_0007/generator/baselines/tpch_sf0_1_pg/prepare.py)
- PostgreSQL `ANALYZE` collects statistics used by the planner. Official docs: https://www.postgresql.org/docs/current/sql-analyze.html
- PostgreSQL planner statistics are what drive row-count estimates and plan selection. Official docs: https://www.postgresql.org/docs/current/planner-stats.html

Case-specific inference:

- The mutation bulk-loads `lineitem` after the baseline statistics have already been collected, but it does not re-run `ANALYZE`.
- Because Q6 filters only on `lineitem`, stale histogram and selectivity estimates on that table are the dominant reason the planner can keep choosing a plan that is appropriate for the old distribution rather than the new one.
- The case stays pure to `stale_statistics` because the query text is unchanged and no supporting index is removed.
