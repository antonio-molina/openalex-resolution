CREATE TEMP TABLE sub_matches AS
WITH choices AS (
 SELECT g.survivor,a.ref,a.witnesses AS anchors,
  ARRAY(SELECT AS STRUCT w,k,ts,paper FROM UNNEST(s.witnesses)
    QUALIFY ROW_NUMBER() OVER(PARTITION BY paper ORDER BY ts DESC,w,k)=1
    ORDER BY ts DESC,w,k LIMIT 2) AS members
 FROM sub_groups g JOIN sub_supported s USING(survivor)
 JOIN sub_anchors a USING(block,kind,signal)
 JOIN sub_profiles p ON p.ref=a.ref
 WHERE s.account IS NULL OR p.account IS NULL OR s.account=p.account
), unique_choice AS (
 SELECT * FROM choices QUALIFY COUNT(*) OVER(PARTITION BY survivor)=1
)
SELECT * FROM unique_choice
