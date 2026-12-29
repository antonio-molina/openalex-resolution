CREATE TEMP TABLE eq_rare_teams AS
SELECT w,ARRAY(SELECT AS STRUCT member.k,member.block FROM UNNEST(members) member
 WHERE member.frequency BETWEEN 1 AND 16 ORDER BY member.k) AS members
FROM `__TEAMS__`
WHERE (SELECT COUNTIF(member.frequency BETWEEN 1 AND 16) FROM UNNEST(members) member)>=2
