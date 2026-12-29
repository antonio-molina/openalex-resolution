CREATE TEMP TABLE xid_review_cases AS
WITH positive_input AS (
 SELECT w,k,reason,previous_ref,best,CAST(NULL AS STRING) AS decline,FALSE AS new_profile
 FROM (
   SELECT d.w,d.k,d.reason,d.previous_ref,
    ARRAY_AGG(STRUCT(d.profile_ref AS ref,d.points,d.publications,d.proof) LIMIT 1)[OFFSET(0)] AS best
   FROM xid_draft d WHERE NOT batch_collision GROUP BY d.w,d.k,d.reason,d.previous_ref
 )
 QUALIFY ROW_NUMBER() OVER(PARTITION BY reason ORDER BY FARM_FINGERPRINT(FORMAT('positive:%d:%d',w,k)),w,k)<=34
), positive AS (
 SELECT w,k,reason,previous_ref,best.ref AS best_ref,CAST(NULL AS STRING) AS rival_ref,
   best.points,best.publications,best.proof,decline
 FROM positive_input ORDER BY FARM_FINGERPRINT(FORMAT('positive:%d:%d',w,k)),w,k LIMIT 100
), rejected_candidates AS (
 SELECT d.w,d.k,d.reason,d.best,d.rival
 FROM (__DECISION_UNION__) d
 WHERE d.reason NOT IN ('recurring_distinctive_coauthor','corroborating_institution_history',
                        'coauthor_and_institution_on_separate_papers')
 QUALIFY ROW_NUMBER() OVER(PARTITION BY reason ORDER BY FARM_FINGERPRINT(FORMAT('decline:%d:%d',w,k)),w,k)<=13
), rejected AS (
 SELECT d.w,d.k,d.reason,p.ref AS previous_ref,d.best.ref AS best_ref,d.rival.ref AS rival_ref,
   d.best.points,d.best.publications,d.best.proof,d.reason AS decline
 FROM rejected_candidates d JOIN xid_positions p USING(w,k)
 UNION ALL
 SELECT d.w,d.k,'batch_publication_collision',d.previous_ref,d.profile_ref,CAST(NULL AS STRING),d.points,d.publications,d.proof,
   'batch_publication_collision'
 FROM xid_draft d WHERE d.batch_collision
 QUALIFY ROW_NUMBER() OVER(ORDER BY FARM_FINGERPRINT(FORMAT('collision:%d:%d',w,k)),w,k)<=8
), empty_cases AS (
 SELECT p.w,p.k,'no_contextual_postings',p.ref,CAST(NULL AS STRING),CAST(NULL AS STRING),
   CAST(NULL AS INT64),CAST(NULL AS INT64),CAST(NULL AS STRING),'no_contextual_postings'
 FROM xid_positions p LEFT JOIN (SELECT w,k FROM (__DECISION_UNION__)) d USING(w,k)
 WHERE p.pending AND d.w IS NULL
 QUALIFY ROW_NUMBER() OVER(ORDER BY FARM_FINGERPRINT(FORMAT('no-context:%d:%d',w,k)),w,k)<=12
), combined_rejections AS (
 SELECT * FROM rejected UNION ALL SELECT * FROM empty_cases
)
SELECT * FROM positive UNION ALL
SELECT * FROM (SELECT * FROM combined_rejections ORDER BY FARM_FINGERPRINT(FORMAT('negative:%d:%d',w,k)),w,k LIMIT 100)
