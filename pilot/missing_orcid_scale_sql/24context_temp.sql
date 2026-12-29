CREATE TEMP TABLE m_context AS
WITH matched AS (
 SELECT p.*,
   ARRAY(SELECT AS STRUCT x.i AS i1,y.i AS i2,
          IF(x.exact=y.exact,'exact_raw_affiliation_and_team','shared_raw_affiliation_phrase_and_team') AS rule
         FROM UNNEST(a.affs) x CROSS JOIN UNNEST(b.affs) y
         WHERE x.exact=y.exact OR (ARRAY_LENGTH(p.collaborators)>=3
             AND EXISTS (SELECT 1 FROM UNNEST(x.phrases) word WHERE word IN UNNEST(y.phrases)))
         ORDER BY x.exact=y.exact DESC,x.i,y.i LIMIT 1)[SAFE_OFFSET(0)] AS witness
 FROM m_pairs p JOIN m_aff a ON a.w=p.w1 AND a.k=p.k1 JOIN m_aff b ON b.w=p.w2 AND b.k=p.k2
)
SELECT * FROM matched WHERE witness IS NOT NULL
