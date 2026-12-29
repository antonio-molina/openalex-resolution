CREATE TEMP TABLE eq_est_draft AS
SELECT q.*,s.n AS bylines,b.target IS NULL AS accepted,
 CONCAT('The complete set of profiles agrees on the full name and OpenAlex author ID. On separate works the bylines share a specific affiliation and ',
 IF(q.topic_basis='same_primary_topic','the same primary topic','the same research subfield and a distinctive coauthor'),'.') AS explanation
FROM eq_est_unique q JOIN sub_profiles s ON s.ref=q.previous_ref
LEFT JOIN eq_est_blocked b USING(target)
