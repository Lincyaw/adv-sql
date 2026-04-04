# Notes

This case targets JOB query 2a.

The intended degradation is to remove the `movie_keyword` lookup index on
`keyword_id`, which should preserve query semantics while making the keyword
filter and join path substantially less selective on a real IMDb-derived JOB
dataset.
