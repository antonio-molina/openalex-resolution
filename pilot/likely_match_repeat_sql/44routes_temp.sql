CREATE TEMP TABLE lm_routes AS
WITH provisionally_safe AS (
 SELECT r.* FROM lm_safe_names r LEFT JOIN lm_manual_losers m USING(source) WHERE m.source IS NULL
), unsupported AS (
 SELECT DISTINCT p.source
 FROM provisionally_safe p CROSS JOIN UNNEST(p.path) step
 LEFT JOIN provisionally_safe q ON q.source=step AND q.target=p.target
 WHERE q.source IS NULL
), approved AS (
 SELECT p.* FROM provisionally_safe p LEFT JOIN unsupported u USING(source) WHERE u.source IS NULL
), cores AS (
 SELECT target,ARRAY_AGG(IF(best.target_state='provisional' AND best.source_state='grouped',
      STRUCT(source AS ref,best.source_n AS n),NULL) IGNORE NULLS
      ORDER BY best.score DESC,best.source_n DESC,source LIMIT 1)[SAFE_OFFSET(0)] AS established
 FROM approved GROUP BY target
), rerooted AS (
 SELECT r.*,c.established,COALESCE(c.established.ref=r.source,FALSE) AS reverse,
  CASE WHEN c.established.ref IS NULL THEN r.path
       WHEN c.established.ref=r.source THEN [r.target]
       WHEN c.established.ref IN UNNEST(r.path) THEN ARRAY_SLICE(r.path,0,(
         SELECT pos-1 FROM UNNEST(r.path) entry WITH OFFSET pos WHERE entry=c.established.ref))
       ELSE ARRAY_CONCAT(r.path,[r.target]) END AS final_path
 FROM approved r JOIN cores c USING(target)
)
SELECT IF(reverse,r.target,r.source) AS source,COALESCE(established.ref,r.target) AS target,
 r.best.result AS rule,r.best.score,r.runner.score AS runner_score,
 IF(reverse,r.best.target_n,r.best.source_n) AS source_n,
 COALESCE(established.n,r.best.target_n) AS target_n,
 IF(reverse,r.best.target_state,r.best.source_state) AS source_state,
 IF(established.ref IS NULL,r.best.target_state,'grouped') AS target_state,
 r.best.same_account,r.best.same_id,r.best.team,r.best.aff,r.best.common_topic,r.best.common_subfield,r.best.close_years,
 IF(reverse,r.source,r.direct_target) AS witness_profile,
 final_path AS path_refs,ARRAY_LENGTH(final_path) AS hops,
 IF(reverse,STRUCT(r.best.witness.kind AS kind,r.best.witness.signal AS signal,r.best.witness.r AS l,
                   r.best.witness.l AS r,r.best.witness.members AS members),r.best.witness) AS witness,
 CONCAT('The compatible names are supported by ',
 RTRIM(CONCAT(IF(r.best.same_account,'a shared effective ORCID, ',''),
  IF(r.best.same_id,'a shared OpenAlex author ID, ',''),
  IF(r.best.team,'shared distinctive collaborators, ',''),
  IF(r.best.aff,'affiliation history, ',''),
  IF(r.best.common_topic OR r.best.common_subfield,'related research topics, ',''),
  IF(r.best.close_years,'compatible publication dates, ','')), ', '),'.',
  IF(established.ref IS NOT NULL AND NOT reverse,
     ' The established reference survives this compatible profile group.',''),
  IF(ARRAY_LENGTH(final_path)>1,' The direct match connects to the surviving profile through a conflict-checked group of compatible profiles.','')) AS explanation
FROM rerooted r
