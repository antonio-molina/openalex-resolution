CREATE TEMP TABLE lm_final AS
SELECT p.w,p.k,p.ts,p.previous_ref,p.previous_state,p.ref AS node,p.state AS node_state,
 COALESCE(r.target,p.ref) AS profile_ref,COALESCE(r.target_state,p.state) AS profile_state,
 p.account,p.block,p.held,p.paper,r.source IS NOT NULL AS merged,
 CASE WHEN r.source IS NOT NULL THEN r.explanation
  WHEN p.previous_ref!=p.ref THEN 'The incompatible full name required a separate identity and no plausible match was established.'
  WHEN p.previous_state='grouped_on_hold' THEN 'The legacy hold was lifted for matching. No stronger compatible assignment displaced the existing profile.'
  ELSE NULL END AS final_explanation
FROM lm_positions p LEFT JOIN lm_routes r ON r.source=p.ref
