CREATE TEMP TABLE ta_normalized_review_keys AS
WITH focal AS (
 SELECT w,k,ts,source AS profile_ref,block,paper FROM ta_evaluated_full
 UNION DISTINCT SELECT qw,qk,qts,target,qblock,qpaper FROM ta_evaluated_full
), target_recent AS (
 SELECT w,k,ts,profile_ref,block,paper FROM ta_histories_full
 WHERE profile_ref IN (SELECT DISTINCT target FROM ta_evaluated_full)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY profile_ref ORDER BY published DESC,w DESC,k)<=5
)
SELECT f.*,h.published FROM (SELECT * FROM focal UNION DISTINCT SELECT * FROM target_recent) f
JOIN ta_histories_full h USING(w,k,ts,profile_ref)
