SELECT COUNT(*) AS works,COUNT(DISTINCT work_id) AS distinct_works,SUM(review_positions) AS authorships,
 COUNTIF(authors_count IS DISTINCT FROM review_positions OR publication_year IS NULL
  OR publication_year NOT BETWEEN IF(slice_end=2024,2014,slice_end) AND slice_end) AS errors
FROM work_year
