CREATE TEMP TABLE established_rejections AS
WITH requested AS (SELECT DISTINCT profile_ref FROM established_candidates),
proposals AS (
 SELECT t.w,t.k,t.profile_ref,LOWER(TRIM(REGEXP_REPLACE(IFNULL(s.doi,''),r'^https?://(dx\.)?doi\.org/',''))) AS doi
 FROM established_candidates t JOIN current_works s USING(w)
), history AS (
 SELECT DISTINCT i.profile_ref,i.w,LOWER(TRIM(REGEXP_REPLACE(IFNULL(s.doi,''),r'^https?://(dx\.)?doi\.org/',''))) AS doi
 FROM requested t JOIN inventory i USING(profile_ref) JOIN current_works s USING(w)
), blocked AS (
 SELECT p.w,p.k,'existing_work' AS guard FROM proposals p JOIN history h USING(profile_ref,w)
 UNION ALL SELECT p.w,p.k,'existing_doi' FROM proposals p JOIN history h USING(profile_ref,doi) WHERE p.doi!=''
 UNION ALL SELECT w,k,'proposal_collision' FROM proposals
 QUALIFY COUNT(*) OVER(PARTITION BY profile_ref,w)>1 OR doi!='' AND COUNT(*) OVER(PARTITION BY profile_ref,doi)>1
)
SELECT w,k,ARRAY_AGG(DISTINCT guard ORDER BY guard) AS guards FROM blocked GROUP BY w,k
