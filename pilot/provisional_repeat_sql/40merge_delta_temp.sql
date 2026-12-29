CREATE TEMP TABLE merge_delta AS
WITH witnesses AS (
 SELECT m.membership_key,ARRAY_AGG(STRUCT(m.w,m.k,m.ts) ORDER BY m.w,m.k LIMIT 1)[OFFSET(0)] AS witness
 FROM merge_members m JOIN merge_winners winning USING(membership_key)
 JOIN inventory i USING(w,k,ts) WHERE i.previous_ref=winning.surviving_ref
 GROUP BY m.membership_key
)
SELECT p.w,p.k,p.ts,i.previous_ref,m.surviving_ref AS profile_ref,g.reason_code,g.account,g.seed,
       g.affiliation_key,g.topic,g.collaborator_1,g.collaborator_2,s.witness,m.membership_key
FROM merge_winners m JOIN candidate_groups g USING(membership_key) JOIN witnesses s USING(membership_key) CROSS JOIN UNNEST(g.members) p
JOIN inventory i ON i.w=p.w AND i.k=p.k AND i.ts=p.ts
