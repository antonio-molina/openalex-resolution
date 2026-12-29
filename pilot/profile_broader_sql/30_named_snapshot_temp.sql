CREATE TEMP TABLE bp_named_snapshot AS
SELECT b.w,b.k,b.ts,b.block,b.paper,b.account,p.ref,p.n,p.state,
 f.seed,f.institutions AS aff,f.coauthors AS team,h.published,h.year,h.topic,h.subfield,
 ['named_blocker'] AS strata
FROM `__BASE__` b LEFT JOIN `__MAP__` m ON m.source=b.ref
JOIN `__PROFILES__` p ON p.ref=COALESCE(m.target,b.ref)
JOIN `__FEATURES__` f USING(w,k,ts) JOIN `__WORKS__` h USING(w,ts)
WHERE b.w IN (4293731521,7161984475,4401705059,7155162757,3017071296,7171370507,
  4414516300,7165365507,4212935728,4366274205)
 AND b.account IN ('000000017985118X','0000000297769013','0000000292276826',
                   '0000000263596281','0000000259693628')
