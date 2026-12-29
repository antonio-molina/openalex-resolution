CREATE TEMP TABLE eq_direct_draft AS
SELECT c.*,s.n AS bylines,b.previous_ref IS NULL AS accepted,
 CASE c.family WHEN 'orcid' THEN 'The complete profiles agree on the effective ORCID and full name.'
 WHEN 'seed' THEN CONCAT('The compatible full name and OpenAlex author ID are corroborated by ',
   IF(c.kind='affiliation','a specific shared affiliation','a distinctive shared coauthor'),' on separate works.')
 ELSE CONCAT('The compatible full name is corroborated by ',
   IF(c.kind='affiliation','a specific shared affiliation','a distinctive recurring coauthor'),
   ' on two separate established works.') END AS explanation
FROM eq_unique c JOIN sub_profiles s ON s.ref=c.previous_ref
LEFT JOIN eq_blocked b USING(previous_ref)
