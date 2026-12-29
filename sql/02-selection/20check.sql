WITH grouped AS (
 SELECT c.id,COUNT(f.ts) n,COUNTIF(f.ts=chosen_ts AND ARRAY_LENGTH(f.items)=new_count) current_matches,
 COUNTIF(f.ts=prior_ts AND ARRAY_LENGTH(f.items)=old_count) prior_matches
 FROM controls c LEFT JOIN aff_fields f USING(id) GROUP BY c.id
)
SELECT COUNT(*) ids,COUNTIF(n!=2 OR current_matches!=1 OR prior_matches!=1) errors FROM grouped
