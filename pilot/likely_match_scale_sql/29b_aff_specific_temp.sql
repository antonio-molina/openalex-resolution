CREATE TEMP TABLE lm_aff_specific AS
SELECT DISTINCT h.source,h.target
FROM (
SELECT source,target,kind,signal FROM lm_aff_hits0
 UNION ALL SELECT source,target,kind,signal FROM lm_aff_hits1
 UNION ALL SELECT source,target,kind,signal FROM lm_aff_hits2
 UNION ALL SELECT source,target,kind,signal FROM lm_aff_hits3
) h
JOIN lm_raw_aff_keys k ON REGEXP_EXTRACT(h.signal,r'\|([^|]+)$')=k.signature
WHERE h.kind='context_aff'
