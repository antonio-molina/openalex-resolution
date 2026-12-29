CREATE TEMP TABLE po_postings AS
WITH keys AS (
 SELECT DISTINCT kind,token,signal FROM po_anchor_keys
), mapped AS (
 SELECT f.*,d.profile_ref AS ref,d.profile_state AS state,d.previous_ref,d.previous_state,d.account,
 h.year,h.published,h.topic,h.subfield
 FROM po_features f JOIN `__DRAFT__` d USING(w,k,ts) JOIN `__WORKS__` h USING(w,ts)
), expanded AS (
 SELECT a.*,kind,token,signal FROM mapped a
 CROSS JOIN UNNEST(ARRAY_CONCAT(
 IF(lookup_account IS NULL,[],[STRUCT('account' AS kind,lookup_account AS token,'' AS signal)]),
 ARRAY(SELECT AS STRUCT CONCAT('seed_',kind) AS kind,CAST(a.seed AS STRING) AS token,signal
       FROM UNNEST(ARRAY_CONCAT(ARRAY(SELECT AS STRUCT 'aff' AS kind,s AS signal FROM UNNEST(a.affs) s),
                               ARRAY(SELECT AS STRUCT 'team' AS kind,s AS signal FROM UNNEST(a.teams) s)))
       WHERE a.seed>0),
 ARRAY(SELECT AS STRUCT CONCAT('context_',kind) AS kind,TO_JSON_STRING(STRUCT(x,y)) AS token,signal
       FROM UNNEST(a.tokens) x,UNNEST(a.tokens) y,
       UNNEST(ARRAY_CONCAT(ARRAY(SELECT AS STRUCT 'aff' AS kind,s AS signal FROM UNNEST(a.affs) s),
                          ARRAY(SELECT AS STRUCT 'team' AS kind,s AS signal FROM UNNEST(a.teams) s)))
       WHERE x<y)
 ))
)
SELECT e.* FROM expanded e JOIN keys k USING(kind,token,signal)
