WITH old_redirects AS (
 SELECT r.previous_ref,COALESCE(q.target,r.profile_ref) AS comparator_ref
 FROM `__RELEASE__.profile_redirects` r LEFT JOIN `__ROUTES__` q ON r.profile_ref=q.source
), existing AS (
 SELECT COUNT(*) AS n,COUNTIF(p.ref IS NULL) AS invalid,COUNTIF(a.source IS NOT NULL) AS repointed,
 COUNTIF(r.source IS NOT NULL) AS source_overlap
 FROM old_redirects d LEFT JOIN os_retired a ON d.comparator_ref=a.source
 LEFT JOIN os_final_profiles p ON p.ref=COALESCE(a.target,d.comparator_ref)
 LEFT JOIN os_retired r ON d.previous_ref=r.source
), staged AS (
 SELECT COUNT(*) AS n,COUNTIF(p.ref IS NULL) AS invalid,COUNTIF(a.source IS NOT NULL) AS repointed,
 COUNTIF(s.source IS NOT NULL) AS source_overlap
 FROM `__ROUTES__` d LEFT JOIN os_retired a ON d.target=a.source
 LEFT JOIN os_final_profiles p ON p.ref=COALESCE(a.target,d.target)
 LEFT JOIN os_retired s ON d.source=s.source
), proposed AS (
 SELECT COUNT(*) AS n,COUNT(DISTINCT d.source) AS unique_sources,
 COUNTIF(p.ref IS NULL OR a.ref IS NOT NULL OR d.source=d.target) AS invalid,
 COUNTIF(d.reason='established_profile_merge') AS retired_established,
 COUNTIF(d.reason='fully_attached_provisional') AS retired_provisional
 FROM os_retired d LEFT JOIN os_final_profiles p ON d.target=p.ref
 LEFT JOIN os_final_profiles a ON d.source=a.ref
), missing AS (
 SELECT COUNTIF(f.ref IS NULL AND r.source IS NULL) AS missing_redirects,
 COUNTIF(f.ref IS NOT NULL AND r.source IS NOT NULL) AS false_retirements
 FROM os_profiles b LEFT JOIN os_final_profiles f USING(ref)
 LEFT JOIN os_retired r ON b.ref=r.source
)
SELECT e.n AS historic_sources,c.n AS convergence_sources,n.n AS new_sources,n.unique_sources,
 n.retired_established,n.retired_provisional,e.invalid+c.invalid+n.invalid AS invalid_redirects,
 e.repointed+c.repointed AS repointed_redirects,e.source_overlap+c.source_overlap AS historic_source_overlap,
 missing_redirects,false_retirements
FROM existing e CROSS JOIN staged c CROSS JOIN proposed n CROSS JOIN missing
