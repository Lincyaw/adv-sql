# adv-sql

`adv-sql` is a repository for experimenting with slow-query generation, diagnosis, and repair workflows.

The current implementation is `demo v0`: a minimal PostgreSQL pipeline that proves one agent can generate a slow-query case, another agent can diagnose it from public evidence, and a verifier can confirm the diagnosis and repair.

## Demo V0

The demo is intentionally small:

- one engine: PostgreSQL
- one baseline: `baselines/pg_demo_01/`
- one sample case: `cases/case_0001/`
- two executable entry points:
  - `scripts/slow_query_demo_run.py`
  - `scripts/slow_query_demo_verify.py`

The first sample case models a missing composite index on a recent-orders query.

The repository now also includes an authoritative benchmark baseline:

- `baselines/tpch_sf0_1_pg/`

And a second authoritative benchmark family entry point:

- `baselines/job_imdb_pg/`

This baseline uses TPC-H schema and data generated from `DBGEN`, fixed TPC-H
query variants, and repository-local healthy indexes so the same `run/verify`
pipeline can exercise a non-toy benchmark family.

The JOB baseline vendors the public Join Order Benchmark schema and queries and
can be materialized when an external directory of CSV dumps is provided through
`JOB_IMDB_CSV_DIR`.

## Repository Layout

- `baselines/`
  Healthy starting points that `run` can materialize into case databases.
- `cases/`
  Case-local artifacts split by role and visibility.
- `knowledge/`
  Prompt and role guidance for generator, diagnoser, and verifier agents,
  including benchmark-baseline notes for future stronger datasets.
- `scripts/`
  Repository-local helper scripts and the demo CLI entry points.
- `tests/`
  Lightweight unit and CLI smoke tests for the demo helpers.

## Case Layout

Each case lives under `cases/<case_id>/`.

- `manifest.json`
  Case identity and baseline reference.
- `events.jsonl`
  Append-only event history for generator, runner, diagnoser, and verifier actions.
- `generator/`
  Generator-owned inputs such as `proposal.json`, `references/`, and `scenario/`.
- `public/`
  Diagnoser-visible evidence emitted by `run`.
- `hidden/`
  Hidden truth and run metadata for the verifier.
- `diagnoser/`
  Diagnoser outputs such as `diagnosis.json` and `fix.sql`.
- `verifier/`
  Final verdict emitted by `verify`.

## Sample Pipeline

The `case_0001` happy path is:

1. Generator writes a scenario under `cases/case_0001/generator/scenario/`.
2. `run` restores the baseline, applies scenario changes, and writes public and hidden artifacts.
3. Diagnoser reads only `public/` and writes `diagnosis.json` plus an optional fix.
4. `verify` compares the diagnosis against hidden truth, applies the fix, checks semantic equivalence, and checks performance recovery.

The authoritative `TPC-H` path is currently demonstrated by:

- `baselines/tpch_sf0_1_pg/`
- `cases/case_0003/`

The JOB path is currently scaffolded under:

- `baselines/job_imdb_pg/`
- `cases/case_0004/`

## Running The Demo

Start a local PostgreSQL instance with Docker Compose:

```bash
docker compose -f docker-compose.slow-query-demo.yml up -d
```

Run the sample case:

```bash
PGHOST=127.0.0.1 PGPORT=55432 PGUSER=advsql PGPASSWORD=advsql \
python scripts/slow_query_demo_run.py cases/case_0001
```

Run the authoritative TPC-H case:

```bash
PGHOST=127.0.0.1 PGPORT=55432 PGUSER=advsql PGPASSWORD=advsql \
python scripts/slow_query_demo_run.py cases/case_0003
```

If you already have a JOB IMDb CSV export directory, you can materialize the
JOB baseline the same way:

```bash
PGHOST=127.0.0.1 PGPORT=55432 PGUSER=advsql PGPASSWORD=advsql \
JOB_IMDB_CSV_DIR=/path/to/job_csv \
python scripts/slow_query_demo_run.py cases/case_0004
```

Verify the sample diagnosis and repair:

```bash
PGHOST=127.0.0.1 PGPORT=55432 PGUSER=advsql PGPASSWORD=advsql \
python scripts/slow_query_demo_verify.py cases/case_0001
```

Verify the authoritative TPC-H diagnosis and repair:

```bash
PGHOST=127.0.0.1 PGPORT=55432 PGUSER=advsql PGPASSWORD=advsql \
python scripts/slow_query_demo_verify.py cases/case_0003
```

## Role-Isolated Bundles

To prepare explicit per-role filesystem views for a case:

```bash
python scripts/slow_query_demo_role_views.py cases/case_0003 /tmp/slow-query-role-views
```

This writes three isolated bundles:

- `generator/`
  Includes the case manifest, generator subtree, generator knowledge, and the
  referenced baseline.
- `diagnoser/`
  Includes only the case manifest, public evidence, and diagnoser knowledge.
- `verifier/`
  Includes the case manifest, public evidence, hidden truth, diagnoser outputs,
  and verifier knowledge.

Stop the local PostgreSQL instance:

```bash
docker compose -f docker-compose.slow-query-demo.yml down
```

You can also point the scripts at any external PostgreSQL instance by supplying the standard `PG*` environment variables.

## Current Sample Result

For `cases/case_0001`, the demo currently records:

- baseline execution time: `0.42 ms`
- degraded execution time: `2.109 ms`
- verified repair speedup ratio: `6.820833`
- verdict: `overall_pass = true`

The current verifier output is stored in:

- `cases/case_0001/verifier/verdict.json`

For the authoritative TPC-H case `case_0003`, the current run/verify results are:

- baseline execution time: `12.839 ms`
- degraded execution time: `28.639 ms`
- verified repair speedup ratio: `2.299355`
- verdict: `overall_pass = true`

The authoritative verifier output is stored in:

- `cases/case_0003/verifier/verdict.json`

The JOB baseline is integrated at the baseline level but is not shipped with
the large IMDb CSV dump needed to materialize it locally.

## Artifact Contract

`run` consumes:

- `cases/<case_id>/manifest.json`
- `cases/<case_id>/generator/proposal.json`
- optional research notes and source links under `cases/<case_id>/generator/references/`
- `cases/<case_id>/generator/scenario/case.json`
- optional scenario files such as `config.env`, `data.py`, `data.sql`, `mutate.sql`, and `workload.sql`

`run` produces:

- `cases/<case_id>/public/evidence.json`
- `cases/<case_id>/public/explain.txt`
- `cases/<case_id>/public/explain_analyze.txt`
- `cases/<case_id>/public/metrics.json`
- `cases/<case_id>/hidden/truth.json`
- `cases/<case_id>/hidden/run_report.json`

`verify` consumes:

- `cases/<case_id>/hidden/truth.json`
- `cases/<case_id>/hidden/run_report.json`
- `cases/<case_id>/diagnoser/diagnosis.json`
- optional `cases/<case_id>/diagnoser/fix.sql`
- optional `cases/<case_id>/diagnoser/fix_query.sql`

`verify` checks repair behavior only:

- whether the proposed fix can be applied
- whether query results stay semantically equivalent
- whether the repaired query is faster than the degraded case

It preserves predicted and hidden root-cause labels in `verdict.json`, but it
does not hard-score root-cause matching. If you want to judge diagnosis quality,
run a separate verifier/judge agent over the isolated verifier bundle.

## Campaign Loop

The repository now includes a minimal autoresearch-style loop runner:

```bash
python scripts/slow_query_demo_loop.py init-campaign campaign_tpch_q6 --baseline tpch_sf0_1_pg
python scripts/slow_query_demo_loop.py refresh-research-input campaigns/campaign_tpch_q6
python scripts/slow_query_demo_loop.py generate-candidate campaigns/campaign_tpch_q6 --provider claude
python scripts/slow_query_demo_loop.py materialize-research-view campaigns/campaign_tpch_q6 /tmp/slow_query_research_view
python scripts/slow_query_demo_loop.py promote-candidate-mutations campaigns/campaign_tpch_q6
python scripts/slow_query_demo_loop.py stage-current-candidate campaigns/campaign_tpch_q6 --case-id case_0100
python scripts/slow_query_demo_loop.py run-once campaigns/campaign_tpch_q6 --case-id case_0100
python scripts/slow_query_demo_loop.py diagnose-case cases/case_0100 --provider claude
python scripts/slow_query_demo_loop.py judge-once campaigns/campaign_tpch_q6 case_0100
python scripts/slow_query_demo_loop.py score-case campaigns/campaign_tpch_q6 case_0100
python scripts/slow_query_demo_loop.py record-decision campaigns/campaign_tpch_q6 case_0100 --decision accept --reason "pure atom and useful slowdown"
python scripts/slow_query_demo_loop.py run-autoresearch campaigns/campaign_tpch_q6 --iterations 4 --min-value-score 10 --provider claude
```

Each campaign owns:

- `campaigns/<campaign_id>/program.md`
- `campaigns/<campaign_id>/workspace/research_input.json`
- `campaigns/<campaign_id>/workspace/research_prompt.md`
- `campaigns/<campaign_id>/workspace/current_candidate/`
- `campaigns/<campaign_id>/workspace/role_views/`
- `campaigns/<campaign_id>/memory/research_log.jsonl`
- `campaigns/<campaign_id>/memory/accepted_cases.jsonl`
- `campaigns/<campaign_id>/memory/rejected_cases.jsonl`
- `campaigns/<campaign_id>/memory/judged_cases.jsonl`
- `campaigns/<campaign_id>/memory/scored_cases.jsonl`
- `campaigns/<campaign_id>/memory/autoresearch_runs.jsonl`

The loop is intentionally small:

- `refresh-research-input` builds the research context from the campaign program, baseline, and recent memory
- `generate-candidate` selects the next repository-local template candidate and writes `candidate_mutations.json` plus research notes into `workspace/current_candidate/`
- `materialize-research-view` creates an isolated research-agent bundle with campaign inputs, generator knowledge, and the referenced baseline
- a research agent writes `research_notes.md` and `candidate_mutations.json` under `workspace/current_candidate/`
- `promote-candidate-mutations` turns those research outputs into concrete proposal/scenario files
- `diagnose-case` runs the CLI diagnoser over the materialized public evidence and emits diagnosis plus an optional repair
- `run-once` stages it into a fresh case under `cases/`
- the existing `run` kernel materializes the benchmark artifacts
- isolated role bundles are rebuilt for generator, diagnoser, verifier, and judge
- `cycle-once` continues through verify and judge only when staged diagnoser outputs already exist
- `judge-once` runs the deterministic repair verifier plus the diagnosis judge and stores the result in campaign memory
- `score-case` computes two campaign metrics for each case: diagnosis accuracy and user-impact score, plus a combined value score
- acceptance and rejection decisions are stored in campaign memory
- `run-autoresearch` executes the full repository-local loop for multiple iterations and stores a trend report in campaign memory

Provider selection:

- `--provider claude` uses `claude -p`
- `--provider codex` uses `codex exec`
- if `--provider` is omitted, the loop prefers `claude`, then `codex`
- if neither CLI is installed, the command fails immediately

`verify` produces:

- `cases/<case_id>/verifier/verdict.json`

## Checks

The current demo code has been checked with:

```bash
uv run ruff check scripts/slow_query_demo_common.py scripts/slow_query_demo_run.py scripts/slow_query_demo_verify.py tests/test_slow_query_demo_common.py tests/test_slow_query_demo_cli.py
uv run mypy scripts/slow_query_demo_common.py scripts/slow_query_demo_run.py scripts/slow_query_demo_verify.py tests/test_slow_query_demo_common.py tests/test_slow_query_demo_cli.py
python -m unittest tests.test_slow_query_demo_common tests.test_slow_query_demo_cli
```

## Current Limitations

- `demo v0` supports PostgreSQL only.
- The shipped baseline `pg_demo_01` is still a toy bootstrap baseline. See
  `knowledge/generator/benchmark_baselines.md` for recommended authoritative
  benchmark families to adopt next.
- The AutoResearch loop requires a working CLI-backed agent (`claude -p` or `codex exec`) and fails fast if neither is available.
- `verify` focuses on root-cause correctness, semantic equivalence, and performance recovery. It does not yet do workload-wide regression checks.
- The repository currently ships one toy baseline, one runnable authoritative
  TPC-H baseline, and one import-ready JOB baseline that depends on an external
  CSV dump.
