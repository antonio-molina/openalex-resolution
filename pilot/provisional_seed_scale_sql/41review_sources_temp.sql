CREATE TEMP TABLE scale_review_sources AS
SELECT c.w,c.k,c.ts,c.seed,c.ref,c.profile_size
FROM scale_core c JOIN (
 SELECT seed,left_ref AS ref FROM scale_review_cases
 UNION DISTINCT SELECT seed,right_ref AS ref FROM scale_review_cases
) r USING(seed,ref)
