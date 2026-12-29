CREATE TEMP TABLE corrected_review_positions AS
WITH witnesses AS (
 SELECT lw AS w,lk AS k FROM corrected_review_selection WHERE lw IS NOT NULL
 UNION DISTINCT SELECT rw,rk FROM corrected_review_selection WHERE rw IS NOT NULL
), refs AS (
 SELECT DISTINCT ref_a AS profile_ref FROM corrected_review_selection
 UNION DISTINCT SELECT DISTINCT ref_b FROM corrected_review_selection WHERE ref_b IS NOT NULL
), recent AS (
 SELECT c.w,c.k FROM corrected_corpus c JOIN refs USING(profile_ref) JOIN `__SCOPE__` s USING(w,ts)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY c.profile_ref ORDER BY s.y DESC,c.w DESC,c.k)<=5
), all_positions AS (
 SELECT * FROM witnesses UNION DISTINCT SELECT * FROM recent
)
SELECT c.w,c.k,c.ts,c.profile_ref,c.profile_state,c.account,s.y,s.doi,
 n.names[SAFE_OFFSET(c.k)] AS raw_name,a.affiliations[SAFE_OFFSET(c.k)].raw AS affiliations
FROM all_positions p JOIN corrected_corpus c USING(w,k) JOIN `__SCOPE__` s USING(w,ts)
JOIN `__NAMES__` n USING(w) JOIN `__AFFILIATIONS__` a USING(w)
