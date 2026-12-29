CREATE TEMP TABLE ta_aliases AS
WITH aligned AS (
 SELECT p.profile_ref,p.w,p.k,p.ts,prev.ts AS earlier,a.raw_name AS alias_raw,a.block AS alias,
 live.names[SAFE_OFFSET(p.k)].block AS short_name,
 ARRAY_LENGTH(REGEXP_EXTRACT_ALL(a.block,r'[\p{L}]{2,}')) AS long_tokens,
 (SELECT COUNT(*) FROM UNNEST(live.names) n
  WHERE n.k!=p.k AND ARRAY_LENGTH(REGEXP_EXTRACT_ALL(n.block,r'[\p{L}]{2,}'))>=2
    AND n.block=prev.names[SAFE_OFFSET(n.k)].block
    AND (SELECT COUNTIF(x.block=n.block) FROM UNNEST(live.names) x)=1
    AND (SELECT COUNTIF(x.block=n.block) FROM UNNEST(prev.names) x)=1) AS aligned_peers
 FROM ta_panel p JOIN ta_versions live ON live.w=p.w AND live.ts=p.ts
 JOIN ta_versions prev ON prev.w=p.w AND prev.ts<p.ts
 CROSS JOIN UNNEST(prev.names) a
 WHERE p.abbreviated AND a.k=p.k AND ARRAY_LENGTH(live.names)=ARRAY_LENGTH(prev.names)
   AND (live.doi IS NULL OR prev.doi IS NULL OR live.doi=prev.doi)
)
SELECT * FROM aligned
WHERE long_tokens>=2 AND aligned_peers>=2
 AND (SELECT COUNTIF(LENGTH(part)>=2) FROM UNNEST(SPLIT(short_name,' ')) part)=1
 AND (SELECT LOGICAL_AND(IF(LENGTH(part)>1,part IN UNNEST(SPLIT(alias,' ')),
    EXISTS(SELECT 1 FROM UNNEST(SPLIT(alias,' ')) t WHERE LENGTH(t)>1 AND STARTS_WITH(t,part))))
      FROM UNNEST(SPLIT(short_name,' ')) part WHERE part!='')
QUALIFY COUNT(DISTINCT alias) OVER(PARTITION BY w,k,ts)=1
 AND ROW_NUMBER() OVER(PARTITION BY w,k,ts ORDER BY earlier DESC)=1
