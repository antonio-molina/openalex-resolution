SELECT COUNT(*) AS profiles,SUM(p.authorships) AS bylines,
 COUNTIF(p.profile_ref IS NULL OR p.authorships!=d.bylines OR p.works!=p.authorships OR p.profile_state!='grouped') AS invalid,
 COUNTIF(d.promoted) AS promoted
FROM `__DEST__.profile_merge_totals` d LEFT JOIN `__DEST__.merged_profiles` p USING(profile_ref)
