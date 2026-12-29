SELECT COUNT(*) AS positions,COUNT(DISTINCT profile_ref) AS profiles,
       COUNTIF(previous_state='held') AS lifted_holds,
       COUNTIF(hold OR automatic_anchor_eligible OR profile_state!='provisional'
         OR previous_ref IS NULL OR source_updated_at IS NULL OR author_offset IS NULL) AS invalid
FROM provisional_profiles
