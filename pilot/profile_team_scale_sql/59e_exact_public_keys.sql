SELECT DISTINCT w,k,profile_ref,UNIX_MICROS(ts) AS source_updated_at_us
FROM (SELECT w,k,ts,profile_ref FROM ct_conflict_positions
 UNION ALL SELECT w,k,ts,profile_ref FROM ct_tie_conflict_positions)
ORDER BY w,k,profile_ref
