SELECT COUNT(*) works,COUNT(DISTINCT id) distinct_works,SUM(LENGTH(dispositions)) positions,
 COUNTIF(dispositions='') empty_works,
 COUNTIF(REGEXP_CONTAINS(dispositions,r'[^PWXSNUITGCRDVY]')
 OR LENGTH(refs)!=64*LENGTH(REGEXP_REPLACE(dispositions,r'[^PWX]',''))) errors
FROM review_export
