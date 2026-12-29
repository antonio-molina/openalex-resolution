SELECT c.w,c.k,c.ts,c.ref,c.state,c.recent_rank,c.y,c.doi,c.account,
 n.names[SAFE_OFFSET(c.k)] AS raw_name,a.affiliations[SAFE_OFFSET(c.k)].raw AS affiliations
FROM indexed_review_members c JOIN `__NAMES__` n USING(w) JOIN `__AFFILIATIONS__` a USING(w)
ORDER BY c.ref,c.recent_rank
