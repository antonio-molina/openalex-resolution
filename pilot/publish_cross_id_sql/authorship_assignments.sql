SELECT a.* REPLACE(
 COALESCE(d.profile_ref,a.profile_ref) AS profile_ref,
 IF(d.w IS NULL,a.profile_state,'grouped') AS profile_state,
 COALESCE(d.reason_code,a.reason_code) AS reason_code,
 IF(d.w IS NULL,a.evidence,TO_JSON(STRUCT(
   d.previous_ref AS previous_profile_ref,d.profile_ref AS recipient_ref,
   CAST(JSON_VALUE(d.payload,'$[6]') AS INT64) AS points,
   SAFE_CAST(JSON_VALUE(d.payload,'$[7]') AS INT64) AS runner_up,
   JSON_VALUE(d.payload,'$[8]')='true' AS runner_up_is_bound,
   CAST(JSON_VALUE(d.payload,'$[9]') AS INT64) AS supporting_publications,
   STRUCT(CAST(JSON_VALUE(d.payload,'$[10][0]') AS INT64) AS papers,
          CAST(JSON_VALUE(d.payload,'$[10][1]') AS INT64) AS recurring_coauthor,
          CAST(JSON_VALUE(d.payload,'$[10][2]') AS INT64) AS institution_history,
          CAST(JSON_VALUE(d.payload,'$[10][3]') AS INT64) AS separate_signals,
          CAST(JSON_VALUE(d.payload,'$[10][4]') AS INT64) AS topic,
          CAST(JSON_VALUE(d.payload,'$[10][5]') AS INT64) AS date) AS ranking,
   ARRAY(SELECT AS STRUCT JSON_VALUE(x,'$[0]') AS work_id,CAST(JSON_VALUE(x,'$[1]') AS INT64) AS author_offset,
      JSON_VALUE(x,'$[2]') AS source_updated_at,JSON_VALUE(x,'$[3]') AS name_rule,
      CAST(JSON_VALUE(x,'$[4]') AS INT64) AS publication_family,
      JSON_VALUE_ARRAY(x,'$[5]') AS institution_signature_digests,JSON_VALUE_ARRAY(x,'$[6]') AS coauthors
    FROM UNNEST(JSON_QUERY_ARRAY(d.payload,'$[11]')) x WITH OFFSET seq ORDER BY seq) AS witnesses))) AS evidence,
 COALESCE(d.explanation,a.explanation) AS explanation)
FROM `__BASE__.authorship_assignments` a LEFT JOIN `__DEST__.attachment_delta` d
 ON a.work_id=CONCAT('https://openalex.org/W',d.w) AND a.source_updated_at=d.ts
 AND a.author_offset=d.k AND a.profile_ref=d.previous_ref AND a.profile_state='provisional'
