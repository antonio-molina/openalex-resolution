CREATE TEMP TABLE scale_routes AS
WITH absorbed AS (
 SELECT s.seed,r.*
 FROM scale_scored s,UNNEST(s.outcome.redirects) r
), anchors AS (
 SELECT * REPLACE(survivor AS old_ref)
 FROM absorbed
 QUALIFY ROW_NUMBER() OVER(PARTITION BY survivor ORDER BY old_ref)=1
), all_members AS (
 SELECT * FROM absorbed UNION ALL SELECT * FROM anchors
)
SELECT seed,FROM_HEX(old_ref) AS old_ref,FROM_HEX(survivor) AS anchor_ref,
 SHA256(CONCAT('scitility-established-seed-merge-v1:',survivor)) AS profile_ref,
 CAST(lw AS INT64) AS lw,CAST(lk AS INT64) AS lk,CAST(rw AS INT64) AS rw,CAST(rk AS INT64) AS rk,
 aff,team,CAST(aff_left AS INT64) AS aff_left,CAST(aff_right AS INT64) AS aff_right,coauthor,op
FROM all_members
