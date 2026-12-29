SELECT (SELECT COUNT(*) FROM broader_work_keys) AS expected,
 (SELECT COUNT(*) FROM broader_bylines) AS bylines,
 (SELECT COUNT(*) FROM broader_headers) AS headers,
 (SELECT COUNT(*) FROM broader_primary) AS primary_topics,
 (SELECT COUNT(*) FROM broader_ranked) AS ranked_topics,
 (SELECT COUNT(*) FROM broader_affiliations) AS affiliations,
 (SELECT COUNT(*) FROM broader_history) AS history,
 (SELECT COUNTIF(NOT exact_current) FROM broader_history) AS wrong_versions,
 (SELECT COUNT(*) FROM broader_bylines b JOIN broader_affiliations a USING(w)
  WHERE ARRAY_LENGTH(authors)!=ARRAY_LENGTH(affiliations)) AS offset_mismatches
