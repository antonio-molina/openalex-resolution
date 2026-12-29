CREATE TEMP TABLE bp_named_history_export AS
WITH matched AS (
 SELECT b.w,b.k,b.ts,b.block,b.account,b.paper,p.ref,p.state AS profile_state,p.n AS profile_size
 FROM `__BASE__` b LEFT JOIN `__MAP__` m ON m.source=b.ref
 JOIN bp_named_refs p ON p.ref=COALESCE(m.target,b.ref) AND p.n<=480
 LEFT JOIN bp_refs other ON other.ref=p.ref
 WHERE other.ref IS NULL
)
SELECT b.* EXCEPT(ts),UNIX_MICROS(b.ts) AS source_updated_at_us,
 f.seed,f.institutions AS aff,f.coauthors AS team,h.year,h.published,h.topic,h.subfield
FROM matched b JOIN `__FEATURES__` f USING(w,k,ts) LEFT JOIN `__WORKS__` h USING(w,ts)
