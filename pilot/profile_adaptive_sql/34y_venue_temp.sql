CREATE TEMP TABLE ar_venue_evidence AS
WITH narrow_journals AS (
 SELECT journal FROM ar_venue_history GROUP BY journal HAVING COUNT(*)<=2000
), candidates AS (
 SELECT s.ref AS a,h.ref AS b,l,r,
   IF(IFNULL(u.subfield=v.subfield,FALSE),57,51) AS strength
 FROM ar_postings s JOIN ar_anchors g USING(kind,token) CROSS JOIN UNNEST(g.anchors) h
 CROSS JOIN UNNEST(s.witnesses) l CROSS JOIN UNNEST(h.witnesses) r
 JOIN ar_venue_history u ON u.w=l.w AND u.ts=l.ts
 JOIN ar_venue_history v ON v.w=r.w AND v.ts=r.ts AND v.journal=u.journal
 LEFT JOIN narrow_journals j ON j.journal=u.journal
 WHERE s.kind='seed' AND g.members<=12 AND s.ref!=h.ref AND l.w!=r.w AND l.paper!=r.paper
   AND (IFNULL(u.subfield=v.subfield,FALSE) AND ABS(u.year-v.year)<=8
        OR j.journal IS NOT NULL AND ABS(u.year-v.year)<=5)
)
SELECT a,b,'likely-match' AS strategy,'seed_exact_name_shared_journal_and_dates' AS reason,strength,
 l.w AS aw,l.k AS ak,l.ts AS ats,r.w AS bw,r.k AS bk,r.ts AS bts
FROM candidates
QUALIFY ROW_NUMBER() OVER(PARTITION BY a,b ORDER BY strength DESC,l.w DESC,r.w DESC,l.k,r.k)=1
