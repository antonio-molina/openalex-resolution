CREATE TEMP TABLE missed_pilot_evidence AS
SELECT m.*,s.y,s.doi,n.names[SAFE_OFFSET(m.k)] AS raw_name,a.affiliations[SAFE_OFFSET(m.k)].raw AS affiliations,
 ARRAY(SELECT AS STRUCT n.names[SAFE_OFFSET(t.k)] AS name,t.block,t.account,t.frequency
       FROM UNNEST(t.members) t WHERE t.k!=m.k) AS team,
 EXISTS(SELECT 1 FROM `__BASE__.case_profile_holds` h WHERE h.profile_ref=m.ref) AS held,
 EXISTS(SELECT 1 FROM `__BASE__.multiple_orcid_holds` h WHERE h.work_id=CONCAT('https://openalex.org/W',CAST(m.w AS STRING)) AND h.source_updated_at=m.ts AND h.author_offset=m.k) AS multi_held
FROM missed_pilot_members m JOIN `__SCOPE__` s USING(w,ts)
JOIN `__NAMES__` n USING(w) JOIN `__AFFILIATIONS__` a USING(w)
LEFT JOIN `__TEAMS__` t USING(w)
