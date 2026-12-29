CREATE TEMP TABLE m_review_export AS
SELECT w,k,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',ts,'UTC') AS source_updated_at,
       y AS publication_year,previous_profile_ref,profile_ref,existing_group,normalized_name,
       peer_w,peer_k,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',peer_ts,'UTC') AS peer_source_updated_at,
       rule,TO_JSON_STRING(collaborators) AS collaborators_json,affiliation_offset,peer_affiliation_offset,
       openalex_candidate_hint,reason_code,explanation
FROM m_delta
