WITH actual_counts AS (
  SELECT work_id,COUNT(*) AS n FROM journal_priority_new_profiles GROUP BY work_id
), checked AS (
  SELECT COUNTIF(t.authors_count IS DISTINCT FROM COALESCE(a.n,0)) AS work_count_mismatches
  FROM journal_priority_new_works t LEFT JOIN actual_counts a USING(work_id)
)
SELECT COUNT(*) AS positions, COUNT(DISTINCT profile_ref) AS profiles, COUNT(DISTINCT work_id) AS works_with_bylines,
       (SELECT COUNT(*) FROM journal_priority_new_works) AS works,
       COUNTIF(hold OR automatic_anchor_eligible OR previous_ref IS NOT NULL) AS invalid,(SELECT work_count_mismatches FROM checked) AS work_count_mismatches
FROM journal_priority_new_profiles
