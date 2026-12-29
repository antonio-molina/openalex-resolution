CREATE TEMP TABLE ef_anchors AS
SELECT a.*,d.previous_ref AS original_ref,d.profile_ref AS target,d.account AS target_account,h.year,h.topic,h.subfield
FROM ef_target_features a JOIN `__DRAFT__` d USING(w,k,ts) JOIN `__WORKS__` h USING(w,ts)
WHERE d.previous_state='grouped' AND d.profile_state='grouped' AND NOT d.held
