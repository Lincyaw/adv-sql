# Benchmark Baseline Candidates

This repository should prefer authoritative benchmark families over toy schemas
 whenever a generator needs a stronger source of data and semantically meaningful
 SQL workloads.

## Recommended Baseline Families

### 1. TPC-H

- Best first target for this repository's next serious baseline.
- Strong fit for slow-query diagnosis on PostgreSQL.
- Comes with business-oriented decision-support queries and a standard data
  generator (`DBGEN`) plus query generator (`QGEN`).
- Good coverage for joins, aggregations, sorting, filtering, and statistics or
  access-path failures.

Primary sources:
- https://www.tpc.org/tpch/default5.asp
- https://www.tpc.org/tpc_documents_current_versions/pdf/tpc-h_v2.18.0.pdf

Why it matters here:
- The TPC-H homepage describes it as a decision-support benchmark with
  business-oriented ad-hoc queries and concurrent data modifications.
- The specification states that QGEN and DBGEN should be used to generate the
  executable query text and the data that populate the TPC-H databases.

### 2. TPC-DS

- Best second target when we want richer query diversity and more realistic BI
  semantics.
- Heavier than TPC-H, but better for varied query classes and query variants.
- Strong fit for diagnosis of complex SQL, data maintenance effects, and query
  variant behavior.

Primary sources:
- https://www.tpc.org/tpc_documents_current_versions/pdf/tpc-ds_v1.4.0.pdf

Why it matters here:
- The specification models a real business-intelligence environment and covers
  reporting, ad hoc, iterative OLAP, and data-mining query classes.
- It explicitly supports functional query definitions and approved query
  variants, which is useful for semantics-preserving slow-query generation.

### 3. Join Order Benchmark (JOB)

- Best research-oriented baseline for query optimization and cardinality issues.
- Uses IMDb-derived data and a fixed query set that is widely used in optimizer
  research.
- Strong fit for hard planner cases, join-order mistakes, and cardinality
  estimation failures.

Primary sources:
- https://github.com/gregrahn/join-order-benchmark
- http://www.vldb.org/pvldb/vol9/p204-leis.pdf

Why it matters here:
- The public query pack links the workload to the VLDB paper "How Good Are Query
  Optimizers, Really?" and to the IMDb data source used in the benchmark.
- This is not an industry certification benchmark like TPC, but it is a de
  facto research benchmark for optimizer behavior.

### 4. TPC-C

- Relevant when the repository expands into transaction-heavy OLTP scenarios.
- Less convenient for the current demo because the workload is transaction-mix
  oriented rather than a small set of standalone slow SQL statements.

Primary sources:
- https://www.tpc.org/tpcc/default5.asp

Why it matters here:
- TPC-C is an OLTP benchmark with five transaction types and a nine-table
  schema. It is authoritative, but it is a worse first fit than TPC-H for the
  current slow-SQL demo contract.

## Recommended Adoption Order

1. TPC-H
2. JOB
3. TPC-DS
4. TPC-C

## Practical Guidance

- Keep `pg_demo_01` only as a demo bootstrap baseline.
- The first production-quality baseline for adversarial generation should come
  from TPC-H or JOB.
- When possible, preserve the original benchmark query semantics and record any
  approved or repository-local query variants explicitly.
