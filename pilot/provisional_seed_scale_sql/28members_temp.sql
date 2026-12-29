CREATE TEMP TABLE scale_members AS
SELECT d.profile_ref,d.w,d.k,s.y,IFNULL(n.names[OFFSET(d.k)],'') AS name,
  NULLIF(REGEXP_REPLACE(LOWER(TRIM(IFNULL(s.doi,''))),r'^(https?://(dx\.)?doi\.org/|doi:\s*)',''),'') AS doi,
  d.account,CONCAT(d.w,':',d.k) IN UNNEST(g.keys) AS guarded
FROM scale_delta d JOIN `__SCOPE__` s USING(w,ts)
JOIN scale_raw_names n USING(w) LEFT JOIN scale_checked_guards g USING(seed)
