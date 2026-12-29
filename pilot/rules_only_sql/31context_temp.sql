CREATE TEMP TABLE rule_context_features AS
WITH contexts AS (
 SELECT p.w,p.k,p.y,p.profile,p.exact_full_name,p.compatible_full_name,p.same_valid_raw_account,
   p.seed_requires_corroboration,ARRAY_LENGTH(g.peer) AS comparable_peer_bylines,
   p.n<=30 AND peer_work.n<=30 AS comparable_team,
   EXISTS(SELECT 1 FROM UNNEST(t.affs) a JOIN UNNEST(peer_aff.affs) b ON a=b) AS raw_match,
   ARRAY_LENGTH(ARRAY(SELECT a FROM UNNEST(team.team) a JOIN UNNEST(peer_team.team) b ON a=b
        WHERE a IS DISTINCT FROM SHA256(p.block) AND b IS DISTINCT FROM SHA256(peer.block))) AS shared_team
 FROM rule_context_pairs p
 JOIN rule_peers g USING(profile) CROSS JOIN UNNEST(g.peer) AS peer
 JOIN work_scope peer_work ON peer_work.w=peer.w
 LEFT JOIN rule_raw_aff t ON p.w=t.w AND p.k=t.k
 LEFT JOIN rule_raw_aff peer_aff ON peer.w=peer_aff.w AND peer.k=peer_aff.k
 LEFT JOIN rule_teams team ON team.w=p.w
 LEFT JOIN rule_teams peer_team ON peer_team.w=peer.w
), peer_features AS (
 SELECT w,k,y,profile,exact_full_name,compatible_full_name,same_valid_raw_account,seed_requires_corroboration,
 ANY_VALUE(comparable_peer_bylines) AS comparable_peer_bylines,
 LOGICAL_OR(raw_match) AS raw_affiliation_match,
 MAX(IF(comparable_team,shared_team,NULL)) AS shared_rare_collaborators,
 LOGICAL_OR(raw_match AND comparable_team AND shared_team>=2) AS shadow_context_rule
 FROM contexts GROUP BY w,k,y,profile,exact_full_name,compatible_full_name,same_valid_raw_account,seed_requires_corroboration
), profile_aff AS (
 SELECT FROM_HEX(profile_ref) AS profile,ARRAY_AGG(DISTINCT institution_id) AS institutions
 FROM `singular-ally-404614.openalex_resolution_sept26_replay_2014_2026_v1.profile_institutions`
 GROUP BY profile
)
SELECT m.*,EXISTS(SELECT 1 FROM UNNEST(i.institutions) a JOIN UNNEST(c.institutions) b ON a=b)
 AS catalog_affiliation_match
FROM peer_features m LEFT JOIN rule_target_inst i USING(w,k) LEFT JOIN profile_aff c USING(profile)
