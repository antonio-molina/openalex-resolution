CREATE TEMP TABLE corrected_team_keys AS
SELECT p.seed,p.profile_ref,p.profile_state,p.block,p.w,p.k,p.seed_corrections,c.k AS evidence_offset,
 f.kind,FARM_FINGERPRINT(f.token) AS signature
FROM corrected_generic_positions p JOIN corrected_teams t USING(w)
CROSS JOIN UNNEST(t.members) c CROSS JOIN UNNEST([
 STRUCT('shared_valid_coauthor_orcid' AS kind,IF(c.account IS NULL,NULL,CONCAT(c.account,':',c.block)) AS token),
 STRUCT('shared_rare_coauthor_name' AS kind,IF(c.frequency<=64,c.block,NULL) AS token)]) f
WHERE c.k!=p.k AND c.block!=p.block AND f.token IS NOT NULL
