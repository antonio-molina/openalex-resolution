CREATE TEMP TABLE sampled_details AS
SELECT n.w,n.k,n.ts,h.id,h.doi,h.title,h.pub,h.venue,h.topic,
 a.name AS raw_name,a.account AS raw_orcid,IFNULL(f.raw_affiliations,[]) AS raw_affiliations,
 s.n,IFNULL(t.team,[]) AS collaborators
FROM rule_needed n
JOIN raw_core s USING(w)
JOIN sampled_headers h USING(w)
CROSS JOIN UNNEST(s.authors) a WITH OFFSET off
LEFT JOIN sampled_affiliations f ON f.w=n.w AND f.k=n.k
LEFT JOIN rule_teams t ON t.w=n.w
WHERE off=n.k
