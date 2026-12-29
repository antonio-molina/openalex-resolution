WITH via AS (
 SELECT case_id,ref,ARRAY_AGG(DISTINCT kind ORDER BY kind) AS paths,COUNT(DISTINCT FORMAT('%d:%d',w,k)) AS witnesses
 FROM missed_pilot_witnesses
 GROUP BY case_id,ref
), options AS (
 SELECT s.case_id,COALESCE(r.survivor,p.established_ref) AS ref,['prior_tie'] AS paths,0 AS witnesses
 FROM missed_pilot_sample s JOIN `__OPTIONS__` p ON s.profile_ref=p.provisional_ref
 LEFT JOIN `__BASE__.profile_merge_routes` r ON r.previous_ref=p.established_ref
 WHERE s.stratum='tied_established'
), combined AS (
 SELECT case_id,ref,ARRAY_CONCAT_AGG(paths) AS paths,MAX(witnesses) AS witnesses
 FROM (SELECT * FROM via UNION ALL SELECT * FROM options) GROUP BY case_id,ref
), counted AS (
 SELECT case_id, COUNT(*) AS candidates,SUM(witnesses) AS witnesses,
 ARRAY_AGG(STRUCT(ref,paths,witnesses) ORDER BY ref LIMIT 33) AS refs FROM combined GROUP BY case_id
)
SELECT s.*, c.candidates,c.witnesses,c.refs
FROM missed_pilot_sample s LEFT JOIN counted c USING(case_id)
ORDER BY stratum,sample_rank
