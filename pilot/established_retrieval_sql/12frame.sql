SELECT period,account_stratum,ANY_VALUE(population) AS population,COUNT(*) AS sampled,
 COUNTIF(control_state='grouped') AS control_additions,COUNTIF(held) AS held,
 COUNT(DISTINCT TO_JSON_STRING(STRUCT(w,k,ts))) AS distinct_positions
FROM ef_frame GROUP BY period,account_stratum ORDER BY period DESC,account_stratum
