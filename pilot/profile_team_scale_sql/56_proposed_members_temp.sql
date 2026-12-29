CREATE TEMP TABLE ct_members_checked AS
WITH choices AS (
 SELECT b.bundle,b.focal,b.rule,b.strength,b.papers AS witness_papers,p.*,
 ROW_NUMBER() OVER(PARTITION BY p.profile_ref ORDER BY
   CASE rule WHEN 'competing_profiles_joined_and_byline_added' THEN 0 WHEN 'unique_recurring_team' THEN 1 ELSE 2 END,
   b.strength DESC,b.papers DESC,b.bundle) AS preference,
 IF(b.rule='unique_recurring_team',b.focal,
   FIRST_VALUE(p.profile_ref) OVER(PARTITION BY b.bundle ORDER BY
   (p.state='grouped') DESC,(p.account IS NOT NULL) DESC,p.n DESC,p.profile_ref)) AS survivor
 FROM ct_group_checked b CROSS JOIN UNNEST(b.members) member JOIN ct_profiles p ON p.profile_ref=member
)
SELECT * FROM choices
QUALIFY COUNTIF(preference!=1) OVER(PARTITION BY bundle)=0
