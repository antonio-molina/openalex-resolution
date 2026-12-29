CREATE TEMP TABLE corrected_affiliation_keys AS
WITH texts AS (
 SELECT p.*,j AS evidence_offset,
 ARRAY(SELECT tok FROM UNNEST(REGEXP_EXTRACT_ALL(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(raw,NFKC),
     r'\[email redacted\]',''),r'[\p{L}\p{Nd}]+')) tok WITH OFFSET z ORDER BY z) AS words
 FROM corrected_generic_positions p JOIN `__AFFILIATIONS__` a USING(w)
 CROSS JOIN UNNEST(a.affiliations[SAFE_OFFSET(p.k)].raw) raw WITH OFFSET j
), features AS (
 SELECT *, ARRAY_CONCAT([STRUCT('normalized_raw_affiliation' AS kind,ARRAY_TO_STRING(words,' ') AS token)],
   ARRAY(SELECT AS STRUCT 'specific_shared_institution_phrase' AS kind,ARRAY_TO_STRING(phrase,' ') AS token
     FROM (SELECT ARRAY_SLICE(words,i,i+4) AS phrase FROM UNNEST(GENERATE_ARRAY(0,ARRAY_LENGTH(words)-5)) i)
     WHERE EXISTS (SELECT 1 FROM UNNEST(phrase) tok WHERE tok IN UNNEST(SPLIT(
       'university universite universidad universitat universidade universität institute institut instituto hospital clinique college academy laboratory institutet',' ')))
      AND (SELECT COUNT(DISTINCT tok) FROM UNNEST(phrase) tok WHERE REGEXP_CONTAINS(tok,r'^\p{L}+$') AND
        tok NOT IN UNNEST(SPLIT('university universite universidad universitat universidade universität institute institut instituto hospital clinique college academy laboratory institutet medical center centre department faculty research school of the and for de la los del et des at in science sciences',' ')))>=2)) AS tokens
 FROM texts WHERE (SELECT COUNTIF(REGEXP_CONTAINS(tok,r'\p{L}')) FROM UNNEST(words) tok)>=4
)
SELECT seed,profile_ref,profile_state,block,w,k,seed_corrections,evidence_offset,
 f.kind,FARM_FINGERPRINT(f.token) AS signature
FROM features CROSS JOIN UNNEST(tokens) f
