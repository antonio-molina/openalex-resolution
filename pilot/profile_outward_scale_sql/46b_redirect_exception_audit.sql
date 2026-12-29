WITH published_targets AS (
 SELECT DISTINCT p.previous_ref FROM os_core p
 JOIN (SELECT DISTINCT published_target FROM os_redirect_exceptions) t ON t.published_target=p.previous_ref
), historic AS (
 SELECT COUNT(*) AS inherited_exceptions, COUNT(DISTINCT r.previous_ref) AS unique_inherited_sources,
  COUNT(DISTINCT r.published_target) AS inherited_target_count,
  COUNTIF(r.comparator_target_active) AS newly_unresolvable,
  COUNTIF(r.published_target!=r.comparator_target OR r.comparator_target!=r.proposed_target) AS changed_exception_targets,
  COUNTIF(p.previous_ref IS NOT NULL) AS exceptions_with_active_published_target,
  COUNTIF(h.previous_ref IS NOT NULL) AS exceptions_with_existing_next_hop
 FROM os_redirect_exceptions r LEFT JOIN `__RELEASE__.profile_redirects` h ON h.previous_ref=r.published_target
 LEFT JOIN published_targets p ON p.previous_ref=r.published_target
), new_routes AS (
 SELECT COUNTIF(f.ref IS NULL) AS invalid_new_redirects
 FROM os_retired d LEFT JOIN os_final_profiles f ON f.ref=d.target
), comparator AS (
 SELECT COUNTIF(f.ref IS NULL) AS invalid_comparator_redirects
 FROM `__ROUTES__` d LEFT JOIN os_retired a ON a.source=d.target
 LEFT JOIN os_final_profiles f ON f.ref=COALESCE(a.target,d.target)
)
SELECT * FROM historic CROSS JOIN new_routes CROSS JOIN comparator
