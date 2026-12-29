SELECT COUNT(*) AS positions,COUNT(DISTINCT FORMAT('%d:%d:%d',w,k,UNIX_MICROS(ts))) AS unique_positions,
 COUNTIF(account IS NOT NULL) AS usable_account,
 COUNTIF(ARRAY_LENGTH(aff)>0 OR ARRAY_LENGTH(team)>0) AS has_context
FROM bp_panel
