CREATE TEMP TABLE corrected_generic_positions AS
WITH active AS (
 SELECT c.w,c.k,c.seed,c.profile_ref,c.profile_state,c.block,c.repeated,c.explicit_hold,c.full_name,
  f.corrected_positions AS seed_corrections,
  COUNT(*) OVER(PARTITION BY c.w,c.seed) AS seed_positions_on_work,
  h.clear_hold
 FROM corrected_corpus c JOIN corrected_seed_frame f USING(seed)
 LEFT JOIN corrected_hold_recheck h USING(profile_ref)
 WHERE (f.established_refs>0 OR f.corrected_positions>0) AND f.profiles<=64 AND f.positions<=256
)
SELECT w,k,seed,profile_ref,profile_state,block,seed_corrections
FROM active
WHERE seed_positions_on_work=1 AND NOT repeated AND NOT explicit_hold AND full_name
 AND (profile_state!='grouped_on_hold' OR clear_hold)
