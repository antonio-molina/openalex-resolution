WITH changed_profiles AS (SELECT DISTINCT profile_ref FROM merge_delta), members AS (
 SELECT d.profile_ref,d.w,i.account,
        NULLIF(LOWER(TRIM(REGEXP_REPLACE(IFNULL(s.doi,''),r'^https?://(dx\.)?doi\.org/',''))),'') AS doi
 FROM changed_profiles m JOIN draft_index d USING(profile_ref)
 JOIN inventory i USING(w,k,ts) JOIN current_works s USING(w,ts)
), checked AS (
 SELECT profile_ref,COUNT(*) AS n,COUNT(DISTINCT w) AS works,COUNT(DISTINCT account) AS accounts,
        COUNTIF(doi IS NOT NULL) AS with_doi,COUNT(DISTINCT doi) AS dois
 FROM members GROUP BY profile_ref
)
SELECT COUNT(*) AS merged_profiles,COUNTIF(n!=works OR accounts>1 OR with_doi!=dois) AS invalid
FROM checked
