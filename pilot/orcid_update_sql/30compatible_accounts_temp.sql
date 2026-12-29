CREATE TEMP TABLE update_compatible_accounts AS
WITH forms AS (
 SELECT account,ARRAY(
    SELECT AS STRUCT name,ARRAY(
       SELECT token FROM UNNEST(REGEXP_EXTRACT_ALL(
         REGEXP_REPLACE(NORMALIZE(name,NFD),r'\p{M}',''),r'[\p{L}]+')) token ORDER BY token) AS words
    FROM UNNEST(all_names) name ORDER BY name) AS forms
 FROM update_account_plan
 WHERE stage IN ('check_existing_profile_names','check_new_profile_names')
   AND ARRAY_LENGTH(all_names)<=8
), pairs AS (
 SELECT f.account,l.words AS left_words,r.words AS right_words,ARRAY(
   SELECT AS STRUCT tok,
      (SELECT COUNTIF(x=tok) FROM UNNEST(l.words) x) AS nl,
      (SELECT COUNTIF(x=tok) FROM UNNEST(r.words) x) AS nr
   FROM (SELECT tok FROM UNNEST(l.words) tok UNION DISTINCT SELECT tok FROM UNNEST(r.words) tok)
 ) AS counts
 FROM forms f CROSS JOIN UNNEST(f.forms) l WITH OFFSET li CROSS JOIN UNNEST(f.forms) r WITH OFFSET ri
 WHERE li<ri
), evidence AS (
 SELECT account,left_words,right_words,
   (SELECT IFNULL(SUM(IF(LENGTH(tok)>=2,LEAST(nl,nr),0)),0) FROM UNNEST(counts)) AS shared_full,
   ARRAY(SELECT tok FROM UNNEST(counts) CROSS JOIN UNNEST(GENERATE_ARRAY(1,GREATEST(nl-nr,0))) n) AS left_only,
   ARRAY(SELECT tok FROM UNNEST(counts) CROSS JOIN UNNEST(GENERATE_ARRAY(1,GREATEST(nr-nl,0))) n) AS right_only
 FROM pairs
), assessed AS (
 SELECT account,shared_full>=2 AND (
  TO_JSON_STRING(left_words)=TO_JSON_STRING(right_words)
  OR (
    NOT EXISTS (SELECT 1 FROM UNNEST(left_only) t WHERE LENGTH(t)!=1)
    AND NOT EXISTS (
      SELECT t FROM UNNEST(left_only) t GROUP BY t
      HAVING COUNT(*)>(SELECT COUNTIF(LENGTH(u)>=2 AND STARTS_WITH(u,t)) FROM UNNEST(right_only) u)
    )
  )
  OR (
    NOT EXISTS (SELECT 1 FROM UNNEST(right_only) t WHERE LENGTH(t)!=1)
    AND NOT EXISTS (
      SELECT t FROM UNNEST(right_only) t GROUP BY t
      HAVING COUNT(*)>(SELECT COUNTIF(LENGTH(u)>=2 AND STARTS_WITH(u,t)) FROM UNNEST(left_only) u)
    )
  )
 ) AS compatible
 FROM evidence
), evaluated AS (
 SELECT f.account,
  EXISTS (SELECT 1 FROM UNNEST(f.forms) v
      WHERE (SELECT COUNTIF(LENGTH(t)>=2) FROM UNNEST(v.words) t)<2) AS incomplete_name,
  COUNTIF(e.compatible IS FALSE) AS incompatible_pairs
 FROM forms f LEFT JOIN assessed e USING(account) GROUP BY f.account,f.forms
)
SELECT a.*,
 CASE WHEN a.stage NOT IN ('check_existing_profile_names','check_new_profile_names') THEN a.stage
      WHEN e.account IS NULL THEN 'too_many_name_forms'
      WHEN e.incomplete_name THEN 'incomplete_name_form'
      WHEN e.incompatible_pairs>0 THEN 'name_forms_need_review'
      WHEN a.anchor_refs=1 THEN 'eligible_existing'
      ELSE 'eligible_new' END AS decision
FROM update_account_plan a LEFT JOIN evaluated e USING(account)
