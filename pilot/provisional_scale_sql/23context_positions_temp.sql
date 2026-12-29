CREATE TEMP TABLE context_positions AS
SELECT i.w,i.k,i.ts,i.seed,i.block,i.profile_ref,a.affiliation_key,a.affiliation_offset,t.topic
FROM inventory i JOIN informative_affiliations a USING(w,k) JOIN current_topics t USING(w)
LEFT JOIN profile_catalog p USING(profile_ref)
WHERE i.full_name AND NOT i.repeated
  AND (i.profile_ref IS NULL AND i.account IS NULL OR p.active AND i.profile_state='grouped')
