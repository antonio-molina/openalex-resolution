CREATE TEMP TABLE indexed_frame AS
SELECT a.account,a.cohort,a.stratum,a.old_refs,a.old_positions,
 COUNT(p.ref) AS refs,COALESCE(SUM(p.positions),0) AS positions,COUNTIF(p.state='provisional') AS provisionals,
 COUNTIF(p.state='grouped') AS established,COALESCE(SUM(p.guarded),0) AS guarded
FROM subgroup_panel a LEFT JOIN indexed_postings p USING(account)
GROUP BY account,cohort,stratum,old_refs,old_positions
