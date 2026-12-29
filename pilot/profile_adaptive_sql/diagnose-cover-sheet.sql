WITH membership AS (
 SELECT a.kind,a.token,a.members FROM ar_anchors a
 WHERE (a.kind='seed' AND a.members>60) OR (a.kind='orcid' AND a.members>128)
)
SELECT k.kind,COUNT(DISTINCT k.token) AS capped_postings,COUNT(DISTINCT p.ref) AS exposed_profiles,
 COUNT(DISTINCT IF(r.state='provisional',p.ref,NULL)) AS exposed_provisional_profiles
FROM membership k JOIN ar_postings p USING(kind,token) JOIN ar_p00 r USING(ref)
GROUP BY k.kind ORDER BY k.kind
