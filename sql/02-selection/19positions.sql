WITH counts AS (
 SELECT id,ts,ARRAY_LENGTH(items) n,
 (SELECT COUNTIF(NULLIF(TRIM(nm),'') IS NOT NULL) FROM UNNEST(items)) names,
 (SELECT COUNTIF(NULLIF(TRIM(oc),'') IS NOT NULL) FROM UNNEST(items)) orcids
 FROM author_fields
), checks AS (
 SELECT t.id,copies,selected,first_ok,COUNT(*) n_versions,COUNT(DISTINCT ts) times,
 COUNTIF(ts=chosen_ts) winners,COUNTIF(ts=prior_ts) priors,
 COUNTIF(ts=chosen_ts AND n IS DISTINCT FROM new_count OR ts=prior_ts AND n IS DISTINCT FROM old_count) mismatches,
 SUM(IF(ts=chosen_ts,n,0)) chosen_n,SUM(IF(ts=prior_ts,n,0)) prior_n,
 SUM(IF(ts=chosen_ts,names,0)) chosen_names,SUM(IF(ts=prior_ts,names,0)) prior_names,
 SUM(IF(ts=chosen_ts,orcids,0)) chosen_orcids,SUM(IF(ts=prior_ts,orcids,0)) prior_orcids
 FROM trial t LEFT JOIN counts USING(id) GROUP BY t.id,copies,selected,first_ok
)
SELECT copies,selected,first_ok,COUNT(*) ids,
 COUNTIF(n_versions!=copies OR times!=copies OR winners!=1 OR priors!=1 OR mismatches>0) errors,
 SUM(chosen_n) chosen_positions,SUM(prior_n) older_positions,SUM(chosen_names) chosen_names,
 SUM(prior_names) older_names,SUM(chosen_orcids) chosen_orcids,SUM(prior_orcids) older_orcids
FROM checks GROUP BY copies,selected,first_ok ORDER BY ids DESC
