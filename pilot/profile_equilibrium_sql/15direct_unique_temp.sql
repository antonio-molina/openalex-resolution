CREATE TEMP TABLE eq_unique AS
SELECT * FROM eq_candidates QUALIFY COUNT(*) OVER(PARTITION BY previous_ref)=1 AND NOT held_candidate
