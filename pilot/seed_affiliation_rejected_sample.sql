WITH candidate_sets AS (
 SELECT w,k,ANY_VALUE(ts) AS ts,ANY_VALUE(y) AS publication_year,ANY_VALUE(seed) AS openalex_author_number,
        ANY_VALUE(previous_profile_ref) AS retained_profile_ref,COUNT(*) AS candidate_count,
        ARRAY_AGG(STRUCT(profile_ref,peer_name,name_operation,witness,affiliation_offset)
                  ORDER BY CASE name_operation WHEN 'normalized_full_name' THEN 0
                    WHEN 'equivalent_name_tokens' THEN 1 ELSE 2 END,
                    witness.y DESC,witness.w,witness.k,profile_ref LIMIT 3) AS candidates
 FROM `__HITS__` GROUP BY w,k
), withheld AS (
 SELECT c.*,IF(c.candidate_count>1,'competing_profiles','work_or_doi_guard') AS reason_code,
        IFNULL(g.reasons,[]) AS guards,SHA256(TO_JSON_STRING(STRUCT(c.w,c.ts,c.k))) AS sample_hash
 FROM candidate_sets c
 LEFT JOIN `__GUARDS__` g USING(w,k)
 LEFT JOIN `__ACCEPTED__` d USING(w,k)
 WHERE d.w IS NULL AND (c.candidate_count>1 OR g.w IS NOT NULL)
), stratified AS (
 SELECT *,ROW_NUMBER() OVER (PARTITION BY reason_code,publication_year ORDER BY sample_hash,w,k) AS year_rank
 FROM withheld
), sampled AS (
 SELECT * FROM stratified
 QUALIFY ROW_NUMBER() OVER (PARTITION BY reason_code ORDER BY year_rank,sample_hash,w,k)
         <=IF(reason_code='competing_profiles',70,30)
)
SELECT CONCAT(CAST(s.w AS STRING),':',CAST(s.k AS STRING)) AS case_id,
       CONCAT('https://openalex.org/W',CAST(s.w AS STRING)) AS work_id,
       FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',s.ts,'UTC') AS source_updated_at,
       s.k AS author_offset,r.authors[OFFSET(s.k)].name AS raw_name,s.publication_year,
       s.openalex_author_number,s.retained_profile_ref,s.reason_code,s.guards,s.candidate_count,
       ARRAY(SELECT AS STRUCT c.profile_ref,
             CONCAT('https://openalex.org/W',CAST(c.witness.w AS STRING)) AS peer_work_id,
             FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',c.witness.ts,'UTC') AS peer_source_updated_at,
             c.witness.k AS peer_author_offset,c.peer_name,c.name_operation,
             c.affiliation_offset,c.witness.affiliation_offset AS peer_affiliation_offset
             FROM UNNEST(s.candidates) c WITH OFFSET k ORDER BY k) AS candidates
FROM sampled s JOIN `__RAW_CORE__` r USING(w)
ORDER BY publication_year DESC,reason_code,work_id,author_offset
