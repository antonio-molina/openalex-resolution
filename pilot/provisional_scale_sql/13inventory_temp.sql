CREATE TEMP TABLE inventory AS
WITH positioned AS (
  SELECT p.w,p.k,s.ts,p.seed,p.block,p.compact,a.profile_state,
         IF(a.profile_state IN ('grouped','grouped_on_hold'),a.profile_ref,NULL) AS profile_ref,
         a.reason_code AS prior_reason
  FROM `__POSITIONS__` p JOIN current_works s USING(w)
  JOIN `__BASE__.authorship_assignments` a
    ON a.work_id=CONCAT('https://openalex.org/W',CAST(p.w AS STRING)) AND a.source_updated_at=s.ts AND a.author_offset=p.k
  UNION ALL
  SELECT w,k,ts,seed,block,compact,'new_work',NULL,NULL FROM new_core
), valid AS (
  SELECT * EXCEPT(compact),IF(REGEXP_CONTAINS(compact,r'^[0-9]{15}[0-9X]$'),compact,NULL) AS compact
  FROM positioned
)
SELECT * EXCEPT(compact),
       IF(compact IS NOT NULL AND SUBSTR(compact,16,1)=SUBSTR('0123456789X',
           MOD(12-MOD((SELECT SUM(SAFE_CAST(SUBSTR(compact,j,1) AS INT64)*(1 << (16-j)))
                       FROM UNNEST(GENERATE_ARRAY(1,15)) j),11),11)+1,1),compact,NULL) AS account,
       IFNULL(ARRAY_LENGTH(REGEXP_EXTRACT_ALL(block,r'[\p{L}]{2,}'))>=2 AND NOT REGEXP_CONTAINS(block,
             r'(^|[^\p{L}\p{N}_])(consortium|committee|collaboration|study group|investigators|task force|network|working group)([^\p{L}\p{N}_]|$)'),FALSE) AS full_name,
       COUNT(*) OVER(PARTITION BY w,block)>1 AS repeated
FROM valid
