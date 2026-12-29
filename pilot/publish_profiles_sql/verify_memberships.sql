WITH members AS (
 SELECT profile_ref,COUNT(*) AS n,COUNT(DISTINCT work_id) AS works,
 COUNTIF(slice_end=2024) AS historical,COUNTIF(slice_end=2025) AS y25,COUNTIF(slice_end=2026) AS y26,
 COUNT(DISTINCT IF(disposition='proposed_orcid_name',slice_end,NULL)) AS origin_count,
 MAX(IF(disposition='proposed_orcid_name',slice_end,NULL)) AS origin,
 COUNTIF(disposition='matched_2025_orcid_name') AS matched25,
 COUNTIF(disposition='matched_2026_orcid_name') AS matched26
 FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.authorship_assignments`
 WHERE disposition IN ('proposed_orcid_name','matched_2025_orcid_name','matched_2026_orcid_name')
 GROUP BY profile_ref
)
SELECT COUNT(*) AS group_count,SUM(n) AS grouped_authorships,
 COUNTIF(p.profile_ref IS NULL OR m.profile_ref IS NULL OR n!=p.authorships OR m.works!=p.works
  OR historical!=p.historical_authorships OR y25!=p.authorships_2025 OR y26!=p.authorships_2026
  OR origin_count!=1 OR origin IS DISTINCT FROM p.origin_slice_end
  OR (matched25>0 AND p.origin_slice_end!=2025) OR (matched26>0 AND p.origin_slice_end!=2026)) AS errors
FROM `singular-ally-404614.openalex_resolution_sept26_profiles_2014_2026_v1.group_profiles` p FULL JOIN members m USING(profile_ref)
