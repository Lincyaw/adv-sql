Demo v0 sample case:

- baseline: `pg_demo_01`
- target root cause: `missing_suitable_composite_index`
- expected manifestation: broader scan plus explicit sort
- intended repair: recreate the dropped composite index
