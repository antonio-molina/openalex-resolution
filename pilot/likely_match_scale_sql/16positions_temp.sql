CREATE TEMP TABLE lm_positions AS
SELECT p.* REPLACE(
 IF(d.ref IS NULL OR p.state!='grouped_on_hold',p.ref,
  CONCAT('scitility-provisional:',TO_HEX(SHA256(CONCAT('likely-hold-v1:',p.ref,':',p.w,':',p.k,':',UNIX_MICROS(p.ts)))))) AS ref,
 CASE WHEN p.state!='grouped_on_hold' THEN p.state WHEN d.ref IS NULL THEN 'grouped' ELSE 'provisional' END AS state),
 p.ref AS previous_ref,p.state AS previous_state
FROM `__POSITIONS__` p LEFT JOIN lm_detach d USING(ref,block)
