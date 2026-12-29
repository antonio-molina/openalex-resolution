SELECT q.profile_ref,q.role,q.w,q.k,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',q.ts,'UTC') AS ts,q.y,q.doi,q.raw_name,
 h.title,h.publication_date,a.affiliations[SAFE_OFFSET(q.k)].raw AS affiliations
FROM hold_review_work_keys q JOIN hold_review_headers h USING(w,ts)
JOIN `__AFFILIATIONS__` a USING(w)
ORDER BY profile_ref,role,publication_date DESC,w,k
