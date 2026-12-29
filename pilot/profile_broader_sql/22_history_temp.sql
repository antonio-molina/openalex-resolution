CREATE TEMP TABLE bp_history AS
WITH matched AS (
 SELECT b.w,b.k,b.ts,b.block,b.account,b.paper,p.ref,p.state AS profile_state,p.n AS profile_size
 FROM `__BASE__` b LEFT JOIN `__MAP__` m ON m.source=b.ref
 JOIN bp_refs p ON p.ref=COALESCE(m.target,b.ref) AND p.n<=480
)
SELECT b.*,f.seed,f.institutions AS aff,f.coauthors AS team,h.year,h.published,h.topic,h.subfield
FROM matched b JOIN `__FEATURES__` f USING(w,k,ts) LEFT JOIN `__WORKS__` h USING(w,ts)
