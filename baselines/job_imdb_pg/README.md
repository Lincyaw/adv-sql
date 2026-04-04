# JOB Baseline

This baseline vendors the public Join Order Benchmark schema and secondary
indexes and expects an external directory of IMDb CSV dumps at runtime.

Required environment variable:

- `JOB_IMDB_CSV_DIR`

The directory must contain CSV files for all JOB tables:

- `aka_name.csv`
- `aka_title.csv`
- `cast_info.csv`
- `char_name.csv`
- `comp_cast_type.csv`
- `company_name.csv`
- `company_type.csv`
- `complete_cast.csv`
- `info_type.csv`
- `keyword.csv`
- `kind_type.csv`
- `link_type.csv`
- `movie_companies.csv`
- `movie_info.csv`
- `movie_info_idx.csv`
- `movie_keyword.csv`
- `movie_link.csv`
- `name.csv`
- `person_info.csv`
- `role_type.csv`
- `title.csv`
