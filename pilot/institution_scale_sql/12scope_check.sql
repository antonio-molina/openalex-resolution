SELECT COUNT(*) AS works,COUNT(DISTINCT work_num) AS distinct_works,
 SUM(LENGTH(dispositions)) AS positions,COUNTIF(dispositions='') AS empty_works,
 COUNTIF(match_count!=1 OR work_num IS NULL OR LENGTH(dispositions) IS DISTINCT FROM authors_count
   OR publication_date IS NULL) AS invalid,
 COUNTIF(eligible) AS eligible_works,SUM(IF(eligible,LENGTH(dispositions),0)) AS eligible_positions,
 COUNTIF(eligible AND article_review) AS ordinary_works,
 COUNTIF(eligible AND retraction_notice) AS retraction_works,
 COUNTIF(eligible AND indexed_doi AND NOT article_review AND NOT retraction_notice) AS doi_only_works
FROM scope_work
