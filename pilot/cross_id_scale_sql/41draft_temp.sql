CREATE TEMP TABLE xid_draft AS
SELECT p.*,
 EXISTS(SELECT 1 FROM xid_collision_keys c WHERE c.profile_ref=p.profile_ref AND (
   (c.kind='work' AND c.key=CAST(p.w AS STRING)) OR (c.kind='doi' AND c.key=p.doi))) AS batch_collision,
 CONCAT('Compatible names and ',
  CASE p.reason WHEN 'recurring_distinctive_coauthor' THEN 'a distinctive recurring coauthor'
    WHEN 'corroborating_institution_history' THEN 'recurring institutional affiliations'
    ELSE 'a coauthor and an institution on separate papers' END,
  ' support this assignment across ',CAST(p.publications AS STRING),' separate publications.',
  IF(p.runner_up IS NULL,'',CONCAT(IF(p.bound_used,' The profile led any plausible rival by at least ',' The profile led the next plausible candidate by '),
     CAST(p.points-p.runner_up AS STRING),' points.'))) AS explanation
FROM xid_proposals p
