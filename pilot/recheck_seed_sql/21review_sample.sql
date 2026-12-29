WITH ranked AS (
 SELECT d.*,decision='approved_draft' AS accepted,
        SHA256(TO_JSON_STRING(STRUCT(w,k,ts))) AS sample_hash
 FROM seed_recheck_decisions d
), per_stratum AS (
 SELECT *,ROW_NUMBER() OVER (PARTITION BY accepted,y,decision,profile_ref!=final_ref ORDER BY sample_hash,w,k) AS stratum_rank
 FROM ranked
), chosen AS (
 SELECT * FROM per_stratum
 QUALIFY ROW_NUMBER() OVER (PARTITION BY accepted ORDER BY stratum_rank,sample_hash,w,k)<=100
)
SELECT CONCAT(CAST(w AS STRING),':',CAST(k AS STRING)) AS case_id,
       CONCAT('https://openalex.org/W',CAST(w AS STRING)) AS work_id,
       FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',ts,'UTC') AS source_updated_at,k AS author_offset,y AS publication_year,
       seed AS openalex_author_number,previous_profile_ref AS retained_profile_ref,profile_ref AS original_candidate_ref,
       final_ref,published_source_ref,published_source_state,decision,accepted,name_operation,explanation AS support_explanation,
       CONCAT('https://openalex.org/W',CAST(witness.w AS STRING)) AS peer_work_id,
       FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',witness.ts,'UTC') AS peer_source_updated_at,
       witness.k AS peer_author_offset
FROM chosen ORDER BY accepted DESC,publication_year DESC,work_id,author_offset
