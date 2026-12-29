CREATE TEMP TABLE p2_compatible_names AS
WITH tokenized AS (
 SELECT target_name,peer_name,
    REGEXP_EXTRACT_ALL(REGEXP_REPLACE(NORMALIZE(target_name,NFD),r'\p{M}',''),r'[\p{L}]+') AS target_tokens,
    REGEXP_EXTRACT_ALL(REGEXP_REPLACE(NORMALIZE(peer_name,NFD),r'\p{M}',''),r'[\p{L}]+') AS peer_tokens
 FROM p2_name_pairs WHERE target_name!=peer_name
), pairs AS (
 SELECT target_name,peer_name,ARRAY(
    SELECT AS STRUCT tok,(SELECT COUNTIF(x=tok) FROM UNNEST(target_tokens) x) AS nl,
                         (SELECT COUNTIF(x=tok) FROM UNNEST(peer_tokens) x) AS nr
    FROM (SELECT tok FROM UNNEST(target_tokens) tok UNION DISTINCT SELECT tok FROM UNNEST(peer_tokens) tok)
 ) AS counts
 FROM tokenized
), evidence AS (
 SELECT target_name,peer_name,
   (SELECT IFNULL(SUM(IF(LENGTH(tok)>=2,LEAST(nl,nr),0)),0) FROM UNNEST(counts)) AS shared_full,
   ARRAY(SELECT tok FROM UNNEST(counts) CROSS JOIN UNNEST(GENERATE_ARRAY(1,GREATEST(nl-nr,0))) n) AS left_only,
   ARRAY(SELECT tok FROM UNNEST(counts) CROSS JOIN UNNEST(GENERATE_ARRAY(1,GREATEST(nr-nl,0))) n) AS right_only
 FROM pairs
), assessed AS (
 SELECT target_name,peer_name,
  CASE WHEN ARRAY_LENGTH(left_only)=0 AND ARRAY_LENGTH(right_only)=0 THEN 'equivalent_name_tokens'
       WHEN (
         NOT EXISTS (SELECT 1 FROM UNNEST(left_only) t WHERE LENGTH(t)!=1)
         AND NOT EXISTS (SELECT t FROM UNNEST(left_only) t GROUP BY t
           HAVING COUNT(*)>(SELECT COUNTIF(LENGTH(u)>=2 AND STARTS_WITH(u,t)) FROM UNNEST(right_only) u))
       ) OR (
         NOT EXISTS (SELECT 1 FROM UNNEST(right_only) t WHERE LENGTH(t)!=1)
         AND NOT EXISTS (SELECT t FROM UNNEST(right_only) t GROUP BY t
           HAVING COUNT(*)>(SELECT COUNTIF(LENGTH(u)>=2 AND STARTS_WITH(u,t)) FROM UNNEST(left_only) u))
       ) THEN 'initials_or_omitted_tokens' END AS name_operation
 FROM evidence WHERE shared_full>=2
)
SELECT target_name,peer_name,name_operation FROM assessed WHERE name_operation IS NOT NULL
UNION ALL
SELECT target_name,peer_name,'normalized_full_name' FROM p2_name_pairs WHERE target_name=peer_name
