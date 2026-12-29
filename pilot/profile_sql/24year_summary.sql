SELECT publication_year,COUNT(*) AS works,SUM(review_positions) AS authorships,
 COUNTIF(review_positions=0) AS empty_works
FROM work_year GROUP BY publication_year ORDER BY publication_year
