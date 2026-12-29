CREATE TEMP TABLE account_pilot_evidence AS
SELECT m.*,s.y,s.doi,n.names[SAFE_OFFSET(m.k)] AS raw_name,a.affiliations[SAFE_OFFSET(m.k)].raw AS affiliations,
 EXISTS(SELECT 1 FROM `__BASE__.case_profile_holds` h WHERE h.profile_ref=m.ref) AS held,
 EXISTS(SELECT 1 FROM `__BASE__.multiple_orcid_holds` h WHERE h.work_id=CONCAT('https://openalex.org/W',CAST(m.w AS STRING)) AND h.source_updated_at=m.ts AND h.author_offset=m.k) AS multi_held
FROM account_pilot_members m JOIN `__SCOPE__` s USING(w,ts)
JOIN `__NAMES__` n USING(w) JOIN `__AFFILIATIONS__` a USING(w)
