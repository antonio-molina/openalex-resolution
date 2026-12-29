CREATE TEMP TABLE ef_hits AS
WITH inputs AS (
 SELECT * FROM ef_incoming
 WHERE control_state='provisional' AND NOT held AND ARRAY_LENGTH(tokens)>0
), account_hits AS (
 SELECT i.w,i.k,i.ts,a.w AS aw,a.k AS ak,a.ts AS ats
 FROM inputs i JOIN ef_anchors a ON i.account=a.lookup_account
), seed_hits AS (
 SELECT i.w,i.k,i.ts,a.w AS aw,a.k AS ak,a.ts AS ats
 FROM inputs i JOIN ef_anchors a ON i.seed=a.seed AND i.seed>0
 WHERE EXISTS(SELECT 1 FROM UNNEST(a.affs) x WHERE x IN UNNEST(i.institutions))
    OR EXISTS(SELECT 1 FROM UNNEST(a.teams) x WHERE x IN UNNEST(i.coauthors))
), context_keys AS (
 SELECT i.w,i.k,i.ts,x,y,kind,signal FROM inputs i,UNNEST(i.tokens) x,UNNEST(i.tokens) y,
 UNNEST(ARRAY_CONCAT(ARRAY(SELECT AS STRUCT 'aff' AS kind,x AS signal FROM UNNEST(i.institutions) x),
                    ARRAY(SELECT AS STRUCT 'team' AS kind,x AS signal FROM UNNEST(i.coauthors) x))) WHERE x<y
), anchor_keys AS (
 SELECT a.w,a.k,a.ts,x,y,kind,signal FROM ef_anchors a,UNNEST(a.tokens) x,UNNEST(a.tokens) y,
 UNNEST(ARRAY_CONCAT(ARRAY(SELECT AS STRUCT 'aff' AS kind,x AS signal FROM UNNEST(a.affs) x),
                    ARRAY(SELECT AS STRUCT 'team' AS kind,x AS signal FROM UNNEST(a.teams) x))) WHERE x<y
), context_hits AS (
 SELECT DISTINCT i.w,i.k,i.ts,a.w AS aw,a.k AS ak,a.ts AS ats
 FROM context_keys i JOIN anchor_keys a USING(x,y,kind,signal)
), combined AS (
 SELECT * FROM account_hits UNION DISTINCT SELECT * FROM seed_hits UNION DISTINCT SELECT * FROM context_hits
)
SELECT i.w,i.k,i.ts,i.source,i.block,
 a.target,a.original_ref,a.w AS aw,a.k AS ak,a.ts AS ats,a.paper AS apaper,a.block AS ablock,
 IFNULL(i.account=a.target_account,FALSE) AS same_account,
 IFNULL(i.seed=a.seed AND i.seed>0,FALSE) AS same_id,
 ARRAY(SELECT x FROM UNNEST(a.affs) x WHERE x IN UNNEST(i.institutions)) AS aff,
 ARRAY(SELECT x FROM UNNEST(a.teams) x WHERE x IN UNNEST(i.coauthors)) AS team,
 IFNULL(i.subfield=a.subfield,FALSE) AS common_subfield,
 IFNULL(i.topic=a.topic,FALSE) AS common_topic,
 ABS(i.year-a.year)<=5 AS close_years
FROM combined c JOIN inputs i USING(w,k,ts)
JOIN ef_anchors a ON a.w=c.aw AND a.k=c.ak AND a.ts=c.ats
WHERE a.w!=i.w AND a.paper!=i.paper AND a.target!=i.source
