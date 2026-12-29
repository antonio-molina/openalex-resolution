CREATE TEMP TABLE eq_posts AS
WITH byline AS (
 SELECT p.block,p.ref,p.state,p.account,p.w,p.k,p.ts,p.paper,
  f.family,f.seed,f.kind,f.signal
 FROM `__POSITIONS__` p JOIN sub_profiles sp USING(ref)
 CROSS JOIN UNNEST(ARRAY_CONCAT(
  ARRAY(SELECT AS STRUCT family,IF(family='seed',IFNULL(p.seed,0),0) AS seed,'affiliation' AS kind,v AS signal
    FROM UNNEST(p.institutions) v CROSS JOIN UNNEST(['seed','history']) family
    WHERE family='history' OR p.seed>0),
  ARRAY(SELECT AS STRUCT family,IF(family='seed',IFNULL(p.seed,0),0) AS seed,'coauthor' AS kind,v AS signal
    FROM UNNEST(p.coauthors) v CROSS JOIN UNNEST(['seed','history']) family
    WHERE v!=p.block AND (family='history' OR p.seed>0)),
  IF(p.account IS NULL,[],[STRUCT('orcid' AS family,0 AS seed,'orcid' AS kind,p.account AS signal)])
 )) f
 WHERE ((sp.safe AND p.state IN ('grouped','provisional')) OR p.state='grouped_on_hold')
   AND (f.family!='history' OR p.state='grouped' OR p.account IS NULL)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY p.block,p.ref,p.paper,f.family,f.seed,f.kind,f.signal ORDER BY p.ts DESC,p.w,p.k)=1
), profile AS (
 SELECT block,ref,state,MAX(account) AS account,family,seed,kind,signal,COUNT(*) AS papers,
 ARRAY_AGG(STRUCT(w,k,ts,paper) ORDER BY ts DESC,w,k LIMIT 2) AS witnesses
 FROM byline GROUP BY block,ref,state,family,seed,kind,signal
)
SELECT block,family,seed,kind,signal,COUNT(*) AS refs,
 ARRAY_AGG(STRUCT(ref,state,account,papers,witnesses) ORDER BY ref LIMIT 128) AS postings
FROM profile GROUP BY block,family,seed,kind,signal
HAVING COUNTIF(state='provisional')>0
 AND COUNTIF(state IN ('grouped','grouped_on_hold') AND (family!='history' OR papers>=2))>0
