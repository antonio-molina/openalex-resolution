CREATE TEMP TABLE p2_name_pairs AS
WITH target_names AS (
 SELECT DISTINCT seed,affiliation_key,block FROM p2_aff WHERE profile_state='unresolved'
)
SELECT DISTINCT t.block AS target_name,a.block AS peer_name
FROM target_names t JOIN p2_anchor_evidence a USING(seed,affiliation_key)
