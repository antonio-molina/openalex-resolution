CREATE TEMP TABLE merge_members AS
SELECT s.membership_key,s.surviving_ref,s.members AS n,m.w,m.k,m.ts
FROM whole_candidates s JOIN candidate_groups g USING(membership_key) CROSS JOIN UNNEST(g.members) m
WHERE s.incomplete_profiles=0 AND s.partial_profiles<=1
