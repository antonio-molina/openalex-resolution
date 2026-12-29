CREATE TEMP TABLE profile_institutions AS
SELECT p.profile_ref,d.proposal AS institution_id,
 COUNT(*) AS claims,COUNT(DISTINCT p.work_num) AS works,
 FORMAT_DATE('%F',MIN(p.publication_date)) AS first_observed,
 FORMAT_DATE('%F',MAX(p.publication_date)) AS last_observed
FROM affiliation_decisions d JOIN position_state p USING(work_num,author_offset)
WHERE d.proposal IS NOT NULL AND p.profile_ref IS NOT NULL
GROUP BY p.profile_ref,institution_id
