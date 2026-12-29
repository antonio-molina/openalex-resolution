CREATE TEMP TABLE ct_conflict_observations AS
WITH focal AS (
 SELECT c.source AS a,c.target AS b,c.witnesses AS witnesses,'incoming_match' AS origin,c.source AS focal
 FROM ct_ranked c WHERE c.status='orcid_conflict'
), rivals AS (
 SELECT d.a,d.b,ARRAY(SELECT AS STRUCT w.aw AS w,w.ak AS k,w.ats AS ts,
  0 AS year,CAST(NULL AS STRING) AS source_account,w.bw AS qw,w.bk AS qk,w.bts AS qts,
  CAST(NULL AS STRING) AS evidence_account,w.cross_team AS common
 FROM UNNEST(d.direct_proof) w) AS witnesses,'tied_profile_merge' AS origin,d.source AS focal
 FROM ct_rival_direct d WHERE d.status='orcid_conflict' AND ARRAY_LENGTH(d.direct_proof)>0
)
SELECT f.*,a.account AS a_account,b.account AS b_account,a.n AS a_n,b.n AS b_n
FROM (SELECT * FROM focal UNION ALL SELECT * FROM rivals) f
JOIN ct_profiles a ON a.profile_ref=f.a JOIN ct_profiles b ON b.profile_ref=f.b
WHERE a.account_count=1 AND b.account_count=1 AND a.account!=b.account
  AND likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b)))='compatible'
