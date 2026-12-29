WITH touched AS (
 SELECT d.*,
    src.state AS source_state,src.account AS source_account,src.explicit_hold,
    dest.established,dest.held,dest.conflicting_accounts
 FROM xid_draft d JOIN xid_positions src USING(w,k) JOIN xid_profiles dest ON dest.ref=d.profile_ref
 WHERE NOT d.batch_collision
)
SELECT COUNT(*) AS attachments, COUNT(DISTINCT FORMAT('%d:%d',w,k)) AS exact_positions,
 COUNTIF(source_state!='provisional' OR source_account IS NOT NULL OR explicit_hold) AS protected_moves,
 COUNTIF(NOT established OR held OR conflicting_accounts OR previous_ref=profile_ref) AS invalid_recipient,
 COUNTIF(explanation IS NULL OR proof IS NULL OR publications<2 OR points-runner_up<3) AS invalid_proof,
 (SELECT COUNT(*) FROM (SELECT DISTINCT profile_ref FROM touched) p JOIN `__BASE__.profile_redirects` r
      ON p.profile_ref=r.previous_ref) AS retired_recipients
FROM touched
