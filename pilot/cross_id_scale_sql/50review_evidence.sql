SELECT p.*,h.title,h.publication_date,h.doi,h.venue,
 FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',h.ts,'UTC') AS source_updated_at,
 n.names[SAFE_OFFSET(p.k)] AS raw_name,
 ARRAY(SELECT REGEXP_REPLACE(raw,r'[\w.+-]+@[\w.-]+','[email redacted]')
   FROM UNNEST(a.affiliations[SAFE_OFFSET(p.k)].raw) raw) AS raw_affiliations
FROM xid_review_positions p JOIN xid_review_headers h USING(w)
JOIN `__NAMES__` n USING(w) JOIN `__AFFILIATIONS__` a USING(w)
ORDER BY p.role,p.ref,h.publication_date DESC,w,k
