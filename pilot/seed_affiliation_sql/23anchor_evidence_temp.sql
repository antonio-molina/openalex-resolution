CREATE TEMP TABLE p2_anchor_evidence AS
SELECT seed,affiliation_key,block,profile_ref,
       ARRAY_AGG(STRUCT(w,k,y,ts,affiliation_offset)
                 ORDER BY y DESC,w,k,affiliation_offset LIMIT 1)[OFFSET(0)] AS witness
FROM p2_aff WHERE profile_state='grouped'
GROUP BY seed,affiliation_key,block,profile_ref
