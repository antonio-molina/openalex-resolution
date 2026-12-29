WITH flagged AS (
 SELECT COUNT(*) AS flagged_profiles,COUNTIF(h.reviewed_2025) AS prior_2025_flags,
 COUNTIF(h.reviewed_historical) AS historical_flags,
 COUNTIF(p.ref IS NULL OR (h.reviewed_2025 AND (p.authorships_2025>0 OR p.historical_authorships>0))
 OR (h.reviewed_historical AND p.historical_authorships>0)) AS hold_errors
 FROM hold_flags h LEFT JOIN profile_counts p USING(ref)
), cases AS (
 SELECT COUNT(*) AS held_endpoints,COUNT(DISTINCT h.case_id) AS held_cases,
 COUNTIF(g.ref IS NOT NULL) AS grouped_case_endpoints,COUNT(DISTINCT g.ref) AS case_held_group_refs,
 COUNT(DISTINCT IF(f.ref IS NULL,g.ref,NULL)) AS newly_explicit_case_group_holds,
 COUNTIF(w.work_id IS NULL OR h.author_offset NOT BETWEEN 0 AND LENGTH(w.dispositions)-1
  OR (SUBSTR(w.dispositions,h.author_offset+1,1) IN ('P','W','X'))!=(g.ref IS NOT NULL)
  OR h.review_status!='hold_multiple_orcids') AS case_errors
 FROM `singular-ally-404614.openalex_resolution_sept26_2026_v1.multiple_orcid_holds` h
 LEFT JOIN release_work w ON h.work_id=w.work_id AND h.source_updated_at=w.source_updated_at AND w.slice_end=2026
 LEFT JOIN case_memberships g ON h.case_id=g.case_id AND h.side=g.side
 LEFT JOIN hold_flags f ON g.ref=f.ref
)
SELECT * EXCEPT(hold_errors,case_errors),hold_errors+case_errors AS errors FROM flagged CROSS JOIN cases
