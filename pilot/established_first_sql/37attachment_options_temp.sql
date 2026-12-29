CREATE TEMP TABLE established_attachment_options AS
WITH cross_state AS (
 SELECT IF(a.established,d.ref_b,d.ref_a) AS provisional_ref,
        IF(a.established,d.ref_a,d.ref_b) AS established_ref,d.priority
 FROM corrected_pair_decisions d JOIN corrected_profile_evidence a ON a.profile_ref=d.ref_a
 JOIN corrected_profile_evidence b ON b.profile_ref=d.ref_b
 WHERE d.decision='compatible' AND a.established!=b.established
), preferred AS (
 SELECT * FROM cross_state QUALIFY priority=MAX(priority) OVER(PARTITION BY provisional_ref)
)
SELECT *,COUNT(*) OVER(PARTITION BY provisional_ref) AS competing_targets FROM preferred
