CREATE TEMP TABLE indexed_histories AS
WITH manual AS (
 SELECT ref FROM UNNEST(__MANUAL_REFS__) ref
 UNION DISTINCT SELECT profile_ref FROM `__BASE__.profile_redirects` WHERE previous_ref IN UNNEST(__MANUAL_REFS__)
), cases AS (
 SELECT DISTINCT profile_ref AS ref FROM `__BASE__.case_profile_holds`
), wanted AS (
 SELECT DISTINCT p.ref FROM indexed_postings p JOIN indexed_frame f USING(account)
 WHERE f.refs BETWEEN 2 AND 3072 AND f.positions<=4096 AND f.guarded=0 AND f.provisionals>0
), histories AS (
 SELECT c.ref,COUNT(*) AS n,ANY_VALUE(c.state) AS state,COUNT(DISTINCT c.state) AS states,
    LOGICAL_OR(c.explicit_hold OR c.state='grouped_on_hold') AS held,
    LOGICAL_OR(c.repeated) AS repeated,COUNT(DISTINCT c.account) AS accounts,
    COUNT(DISTINCT c.w) AS works
 FROM indexed_corpus c JOIN wanted r USING(ref)
 GROUP BY c.ref
)
SELECT h.*,h.held OR m.ref IS NOT NULL OR d.ref IS NOT NULL AS protected
FROM histories h LEFT JOIN manual m USING(ref) LEFT JOIN cases d USING(ref)
