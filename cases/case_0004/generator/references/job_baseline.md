# JOB Baseline Notes

This case is based on the public Join Order Benchmark query pack and the IMDb
schema used by the benchmark.

Relevant sources:

- https://github.com/gregrahn/join-order-benchmark
- http://www.vldb.org/pvldb/vol9/p204-leis.pdf
- http://event.cwi.nl/da/job/imdb.tgz

Practical note:

- The repo vendors the JOB schema and secondary index SQL.
- Materializing the baseline requires an external directory of JOB IMDb CSV
  dumps supplied via `JOB_IMDB_CSV_DIR`.
