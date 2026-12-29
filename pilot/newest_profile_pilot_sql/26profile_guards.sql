WITH all_evidence AS (
 SELECT ref,current_state,profile_state,missing_profile,held,multi_held
 FROM missed_pilot_evidence
 UNION ALL
 SELECT ref,current_state,profile_state,missing_profile,held,multi_held
 FROM anchor_pilot_evidence
), manual AS (
 SELECT ref FROM UNNEST(__MANUAL_REFS__) ref
 UNION DISTINCT SELECT profile_ref FROM `__BASE__.profile_redirects` WHERE previous_ref IN UNNEST(__MANUAL_REFS__)
), guards AS (
 SELECT ref,ANY_VALUE(COALESCE(current_state,IF(profile_state='provisional','provisional',NULL))) AS state,
   LOGICAL_OR(held OR multi_held OR (missing_profile AND profile_state!='provisional')) AS held
 FROM all_evidence GROUP BY ref
)
SELECT g.ref,g.state,g.held OR m.ref IS NOT NULL AS held
FROM guards g LEFT JOIN manual m USING(ref)
ORDER BY ref
