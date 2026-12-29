CREATE TEMP TABLE latest_test AS
WITH winners AS (
 SELECT id,ts,pub,kind,doi,src,para,flag,positions
 FROM raw_all
 QUALIFY ROW_NUMBER() OVER(PARTITION BY id ORDER BY ts DESC)=1
)
SELECT id,ts,positions,
 IFNULL(pub BETWEEN '2026-01-01' AND '2026-12-31' AND doi IS NOT NULL AND
 ((kind IN ('article','review') AND src!='repository' AND para IS FALSE) OR kind='retraction'),FALSE) selected,
 IFNULL(kind='retraction' OR flag,FALSE) risk
FROM winners
