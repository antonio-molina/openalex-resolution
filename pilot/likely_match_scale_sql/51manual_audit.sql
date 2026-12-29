SELECT COUNTIF(COALESCE(a.target,p.a)=COALESCE(b.target,p.b)) AS merged_verified_distinct_pairs
FROM lm_manual p LEFT JOIN lm_routes a ON p.a=a.source LEFT JOIN lm_routes b ON p.b=b.source
