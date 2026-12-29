CREATE TEMP TABLE indexed_histories AS
WITH manual AS (
 SELECT ref FROM UNNEST(__MANUAL_REFS__) ref
 UNION DISTINCT SELECT profile_ref FROM `__BASE__.profile_redirects` WHERE previous_ref IN UNNEST(__MANUAL_REFS__)
), cases AS (
 SELECT DISTINCT profile_ref AS ref FROM `__BASE__.case_profile_holds`
), histories AS (
 SELECT c.ref,COUNT(*) AS n,ANY_VALUE(c.state) AS state,COUNT(DISTINCT c.state) AS states,
    LOGICAL_OR(c.explicit_hold OR c.state='grouped_on_hold') AS held,
    LOGICAL_OR(c.repeated) AS repeated,COUNT(DISTINCT c.account) AS accounts,
    COUNT(DISTINCT c.w) AS works
 FROM indexed_corpus c JOIN indexed_candidate_refs r USING(ref)
 GROUP BY c.ref
)
SELECT h.*,h.held OR m.ref IS NOT NULL OR d.ref IS NOT NULL AS protected
FROM histories h LEFT JOIN manual m USING(ref) LEFT JOIN cases d USING(ref)
