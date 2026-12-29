WITH moves AS (
 SELECT COUNT(*) AS moves,COUNT(DISTINCT r.source) AS unique_sources,COUNTIF(s.state='grouped_on_hold') AS held_sources,
 SUM(COALESCE(r.moved_bylines,0)) AS moved_bylines,
 SUM(IF(r.source_state='provisional' AND r.target_state='grouped',r.moved_bylines,0)) AS newly_established_bylines,
 COUNTIF(r.source_state='grouped') AS established_refs_retired,
 COUNTIF(d.source IS NOT NULL) AS redirect_chain
 FROM ct_routes r JOIN ct_profiles s ON s.profile_ref=r.source LEFT JOIN ct_routes d ON d.source=r.target
)
SELECT *,ARRAY(SELECT AS STRUCT rule,COUNT(*) AS profiles,SUM(moved_bylines) AS bylines
FROM ct_routes GROUP BY rule ORDER BY rule) AS lanes,
ARRAY(SELECT AS STRUCT status,COUNT(*) AS candidate_pairs FROM ct_ranked GROUP BY status ORDER BY status) AS dispositions,
ARRAY(SELECT AS STRUCT status,COUNT(*) AS bundles FROM ct_bundle_guards GROUP BY status ORDER BY status) AS reviewed_bundles,
(SELECT COUNT(DISTINCT source) FROM ct_shortlist WHERE tied_count>1) AS tied_focals,
(SELECT COUNT(DISTINCT source) FROM ct_rival_direct WHERE ARRAY_LENGTH(direct_proof)>0 AND status='eligible') AS directly_supported_tied_focals
FROM moves
