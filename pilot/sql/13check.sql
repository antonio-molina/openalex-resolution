WITH counts AS (
 SELECT id,COUNT(*) copies,COUNT(DISTINCT ts) times,COUNTIF(eligible AND ts=latest) winners,
 SUM(IF(eligible AND ts=latest,n,0)) positions
 FROM history GROUP BY id
)
SELECT COUNT(*) ids,COUNTIF(times!=copies OR winners>1 OR copies>2 OR TRIM(id)='') invalid,
 (SELECT COUNT(*) FROM keys_in_scope)-COUNT(*) missing_keys,
 SUM(winners) selected,SUM(positions) positions FROM counts
