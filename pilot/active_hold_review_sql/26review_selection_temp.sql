CREATE TEMP TABLE hold_review_selection AS
SELECT *
FROM hold_review_decisions
QUALIFY ROW_NUMBER() OVER(PARTITION BY decision ORDER BY
 FARM_FINGERPRINT(CONCAT('hold-review-sample-v1:',profile_ref)),profile_ref)<=IF(release_hold,50,12)
