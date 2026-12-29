WITH counts AS (
 SELECT id,ts,COUNT(*) n,COUNTIF(code='P') grouped,
 COUNTIF(code='P' AND published_ref IS NULL) missing_ref
 FROM prior_positions GROUP BY id,ts
)
SELECT COUNT(*) works,COUNTIF(d.id IS NULL OR IFNULL(c.n,0)!=LENGTH(w.dispositions)) key_errors,
 SUM(IFNULL(c.n,0)) positions,SUM(IFNULL(c.grouped,0)) grouped_positions,
 SUM(IFNULL(c.missing_ref,0)) missing_refs,
 (SELECT COUNT(*) FROM prior_doi) source_rows,
 (SELECT COUNT(DISTINCT id) FROM prior_doi) distinct_source_keys,
 (SELECT COUNT(*) FROM prior_accounts) valid_positions,
 (SELECT COUNTIF(code='P') FROM prior_accounts) valid_grouped_positions,
 (SELECT COUNT(DISTINCT published_ref) FROM prior_accounts WHERE code='P') groups_valid,
 (SELECT COUNTIF(code='P' AND published_ref IS DISTINCT FROM
   UPPER(TO_HEX(SHA256(TO_JSON_STRING(STRUCT('orcid-name-v2' AS policy,compact,block)))))) FROM prior_accounts) ref_errors,
 (SELECT COUNT(*) FROM version_flags v JOIN prior_doi p USING(id)) work_overlap
FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.work_versions` w
LEFT JOIN counts c ON w.work_id=c.id AND w.source_updated_at=c.ts
LEFT JOIN prior_doi d ON w.work_id=d.id AND w.source_updated_at=d.ts
