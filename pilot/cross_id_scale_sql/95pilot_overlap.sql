SELECT COUNT(*) AS prior_proposals,
 COUNTIF(d.profile_ref=p.profile_ref AND NOT d.batch_collision) AS recovered_same_profile,
 COUNTIF(d.profile_ref IS NOT NULL AND d.profile_ref!=p.profile_ref AND NOT d.batch_collision) AS competing_winner,
 COUNTIF(d.batch_collision) AS joint_collisions,
 COUNTIF(d.profile_ref IS NULL) AS not_proposed,
 COUNTIF(p.verified AND d.profile_ref=p.profile_ref AND NOT d.batch_collision) AS independently_verified_recovered,
 COUNTIF(p.verified) AS independently_verified_total
FROM UNNEST([__PILOT_PROPOSALS__]) p
LEFT JOIN xid_draft d USING(w,k)
