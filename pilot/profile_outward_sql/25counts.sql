WITH byline AS (SELECT w,k,ts,ANY_VALUE(account) AS account FROM po_postings GROUP BY w,k,ts)
SELECT outcome,IF(p.account IS NULL,'without_usable_orcid','with_usable_orcid') AS account_stratum,
 IF(outcome='newly_established',best.rule,NULL) AS rule,COUNT(*) AS bylines
FROM po_joint JOIN byline p USING(w,k,ts) GROUP BY outcome,account_stratum,rule ORDER BY outcome,account_stratum,rule
