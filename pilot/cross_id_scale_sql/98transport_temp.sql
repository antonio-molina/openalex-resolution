CREATE TEMP TABLE xid_transport AS
WITH records AS (SELECT PARSE_JSON(payload) AS p FROM xid_exact_archive)
SELECT TO_JSON_STRING(JSON_ARRAY(
 JSON_QUERY(p,'$.w'),JSON_QUERY(p,'$.k'),JSON_VALUE(p,'$.source_updated_at'),
 JSON_VALUE(p,'$.previous_ref'),JSON_VALUE(p,'$.profile_ref'),JSON_VALUE(p,'$.reason'),
 JSON_QUERY(p,'$.points'),JSON_QUERY(p,'$.runner_up'),JSON_QUERY(p,'$.bound_used'),JSON_QUERY(p,'$.publications'),
 JSON_ARRAY(JSON_QUERY(p,'$.components.papers'),JSON_QUERY(p,'$.components.recurring_coauthor'),
  JSON_QUERY(p,'$.components.institution_history'),JSON_QUERY(p,'$.components.separate_signals'),
  JSON_QUERY(p,'$.components.topic'),JSON_QUERY(p,'$.components.date')),
 TO_JSON(ARRAY(SELECT JSON_ARRAY(JSON_VALUE(w,'$.work_id'),JSON_QUERY(w,'$.author_offset'),
   JSON_VALUE(w,'$.source_updated_at'),JSON_VALUE(w,'$.name_rule'),JSON_QUERY(w,'$.publication_family'),
   JSON_QUERY(w,'$.institution_signature_digests'),JSON_QUERY(w,'$.coauthors'))
  FROM UNNEST(JSON_QUERY_ARRAY(p,'$.witnesses')) w WITH OFFSET seq ORDER BY seq)),
 JSON_VALUE(p,'$.explanation'))) AS payload
FROM records
