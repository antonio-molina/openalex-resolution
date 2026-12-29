CREATE TEMP TABLE position_state AS
WITH positions AS (
 SELECT DISTINCT work_num,author_offset FROM affiliation_claims
), authors AS (
 SELECT p.work_num,p.author_offset,w.publication_date,w.retracted,w.retraction_notice,w.indexed_doi,
 SUBSTR(w.dispositions,p.author_offset+1,1) AS code,
 IF(SUBSTR(w.dispositions,p.author_offset+1,1) IN ('P','W','X'),
  UPPER(SUBSTR(w.group_refs_hex,64*(LENGTH(REGEXP_REPLACE(SUBSTR(w.dispositions,1,p.author_offset+1),r'[^PWX]',''))-1)+1,64)),
  NULL) AS profile_ref,
 w.source_updated_at
 FROM positions p JOIN scope_work w USING(work_num) WHERE w.eligible
), cases AS (
 SELECT DISTINCT SAFE_CAST(REGEXP_EXTRACT(work_id,r'/W([0-9]+)$') AS INT64) AS work_num,source_updated_at,author_offset
 FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.multiple_orcid_holds`
)
SELECT a.work_num,a.author_offset,a.publication_date,a.profile_ref,a.code,
 IFNULL(p.profile_state='grouped_on_hold',FALSE) AS group_held,
 c.work_num IS NOT NULL OR a.code IN ('C','D','G','I','R','T','V','Y') AS position_held,
 a.retracted OR a.retraction_notice OR a.indexed_doi AS sensitive
FROM authors a
LEFT JOIN `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.group_profiles` p USING(profile_ref)
LEFT JOIN cases c USING(work_num,source_updated_at,author_offset)
