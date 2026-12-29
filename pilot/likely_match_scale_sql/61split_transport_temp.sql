CREATE TEMP TABLE lm_split_transport AS
SELECT w,k,UNIX_MICROS(ts) AS source_updated_at_us,previous_ref,node AS detached_ref,profile_ref,profile_state,final_explanation
FROM lm_final WHERE previous_ref!=node
