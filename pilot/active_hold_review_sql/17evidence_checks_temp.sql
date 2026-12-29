CREATE TEMP TABLE hold_evidence_checks AS
WITH evidence_rows AS (
 SELECT c.*,NULLIF(REGEXP_REPLACE(LOWER(TRIM(IFNULL(c.doi,''))),r'^(https?://(dx\.)?doi\.org/|doi:\s*)',''),'') AS doi_key
 FROM hold_current c
), index_counts AS (
 SELECT profile_ref,COUNT(*) AS n,COUNTIF(NOT exact_archive OR raw_name IS NULL OR TRIM(raw_name)='') AS missing
 FROM hold_indexed GROUP BY profile_ref
), compact AS (
 SELECT r.profile_ref,COUNTIF(r.member) AS matched_members,
        COUNTIF(NOT r.exact_key) AS missing_exact_keys,
        COUNTIF(r.raw_name IS NULL OR TRIM(r.raw_name)='') AS missing_current_names,
        COUNT(DISTINCT r.block) AS current_block_count,
        COUNTIF(r.repeated) AS same_name_positions,
        COUNT(*)-COUNT(DISTINCT r.w) AS repeated_work_positions,
        COUNT(DISTINCT IF(r.doi_key IS NOT NULL,r.w,NULL))-COUNT(DISTINCT r.doi_key) AS duplicate_doi_works,
        COUNTIF(r.member AND r.account IS NOT NULL AND r.account!=p.account) AS different_member_accounts,
        COUNT(DISTINCT r.account) AS distinct_reported_accounts
 FROM evidence_rows r JOIN hold_profiles p USING(profile_ref)
 GROUP BY r.profile_ref
)
SELECT p.profile_ref,COALESCE(c.matched_members,0) AS matched_members,
 COALESCE(c.missing_exact_keys,0) AS missing_exact_keys,
 COALESCE(c.missing_current_names,0) AS missing_current_names,
 COALESCE(c.current_block_count,0) AS current_block_count,
 COALESCE(c.same_name_positions,0) AS same_name_positions,
 COALESCE(c.repeated_work_positions,0) AS repeated_work_positions,
 COALESCE(c.duplicate_doi_works,0) AS duplicate_doi_works,
 COALESCE(c.different_member_accounts,0) AS different_member_accounts,
 COALESCE(c.distinct_reported_accounts,0) AS distinct_reported_accounts,
 COALESCE(x.n,0) AS archive_links,COALESCE(x.missing,0) AS missing_archive_links
FROM hold_profiles p LEFT JOIN compact c USING(profile_ref) LEFT JOIN index_counts x USING(profile_ref)
