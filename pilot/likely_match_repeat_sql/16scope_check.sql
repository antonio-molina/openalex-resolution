SELECT COUNT(*) AS deferred_before,
 COUNTIF(b.ref IS NOT NULL) AS still_active,COUNTIF(b.state='grouped') AS established,COUNTIF(b.state='provisional') AS provisional
FROM lm_focus f LEFT JOIN lm_profiles b USING(ref)
