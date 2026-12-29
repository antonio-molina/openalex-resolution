CREATE TEMP TABLE bp_panel AS
WITH requested AS (
 SELECT w,k,ts,ref,stratum FROM bp_frame
 UNION ALL SELECT w,k,ts,ref,stratum FROM bp_targeted
 UNION ALL
 SELECT w,k,ts,COALESCE(m.target,b.ref),'named_blocker' FROM `__BASE__` b
 LEFT JOIN `__MAP__` m ON m.source=b.ref
 WHERE w IN (4293731521,7161984475,4401705059,7155162757,3017071296,7171370507,
  4414516300,7165365507,4212935728,4366274205)
 AND b.account IN ('0000-0001-7985-118X','0000-0002-9776-9013','0000-0002-9227-6826',
                   '0000-0002-6359-6281','0000-0002-5969-3628')
), unique_keys AS (
 SELECT w,k,ts,ref,ARRAY_AGG(DISTINCT stratum ORDER BY stratum) AS strata FROM requested GROUP BY w,k,ts,ref
)
SELECT q.*,b.block,b.paper,b.account,p.state,p.n,f.seed,f.institutions AS aff,f.coauthors AS team,
 h.published,h.year,h.topic,h.subfield
FROM unique_keys q JOIN `__BASE__` b USING(w,k,ts)
JOIN `__PROFILES__` p ON p.ref=q.ref JOIN `__FEATURES__` f USING(w,k,ts)
JOIN `__WORKS__` h USING(w,ts)
WHERE p.state='provisional'
