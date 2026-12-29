WITH attachments AS (
 SELECT a.rule,COUNT(*) AS bylines,COUNT(DISTINCT a.source) AS provisional_sources,
 COUNTIF(c.account IS NULL) AS without_usable_orcid,
 COUNTIF(a.witness_ref!=a.target) AS witness_profile_consolidated
 FROM os_attachments a JOIN os_core c ON c.w=a.w AND c.k=a.k AND c.ts=a.ts
 GROUP BY rule
)
SELECT * FROM attachments ORDER BY bylines DESC,rule
