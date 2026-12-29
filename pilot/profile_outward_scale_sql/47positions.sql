WITH grouped AS (
 SELECT w,k,ts,COUNT(*) AS n FROM os_final GROUP BY w,k,ts
), feature_positions AS (
 SELECT COUNT(*) AS positions,COUNTIF(f.w IS NULL) AS missing_features
 FROM os_core c LEFT JOIN os_features f USING(w,k,ts,shard)
), final_works AS (
 SELECT w,COUNT(DISTINCT ts) AS versions,ANY_VALUE(ts) AS ts FROM os_final GROUP BY w
), works AS (
 SELECT COUNT(*) AS works,COUNTIF(f.versions!=1 OR h.w IS NULL) AS different_versions
 FROM final_works f LEFT JOIN `__WORKS__` h USING(w,ts)
), counts AS (
 SELECT COUNT(*) AS unique_positions,SUM(n) AS positions,COUNTIF(n!=1) AS duplicates FROM grouped
)
SELECT c.*,f.positions AS source_feature_join_positions,missing_features,w.* FROM counts c
CROSS JOIN feature_positions f CROSS JOIN works w
