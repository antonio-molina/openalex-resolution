CREATE TEMP TABLE po_anchor_keys AS
SELECT a.ref,a.w,a.k,a.ts,a.block,a.account,a.paper,a.seed,a.year,a.topic,a.subfield,kind,token,signal
FROM po_anchor_features a
CROSS JOIN UNNEST(ARRAY_CONCAT(
 IF(account IS NULL,[],[STRUCT('account' AS kind,account AS token,'' AS signal)]),
 ARRAY(SELECT AS STRUCT CONCAT('seed_',kind) AS kind,CAST(a.seed AS STRING) AS token,signal
       FROM UNNEST(ARRAY_CONCAT(ARRAY(SELECT AS STRUCT 'aff' AS kind,s AS signal FROM UNNEST(a.institutions) s),
                               ARRAY(SELECT AS STRUCT 'team' AS kind,s AS signal FROM UNNEST(a.coauthors) s)))
       WHERE a.seed>0),
 ARRAY(SELECT AS STRUCT CONCAT('context_',kind) AS kind,TO_JSON_STRING(STRUCT(x,y)) AS token,signal
       FROM UNNEST(a.tokens) x,UNNEST(a.tokens) y,
       UNNEST(ARRAY_CONCAT(ARRAY(SELECT AS STRUCT 'aff' AS kind,s AS signal FROM UNNEST(a.institutions) s),
                          ARRAY(SELECT AS STRUCT 'team' AS kind,s AS signal FROM UNNEST(a.coauthors) s)))
       WHERE x<y)
))
