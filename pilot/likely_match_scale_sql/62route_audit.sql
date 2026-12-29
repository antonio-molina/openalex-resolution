SELECT COUNT(*) AS nodes,COUNT(DISTINCT r.source) AS unique_sources,
 COUNTIF(link.source IS NOT NULL OR r.source=r.target) AS chained_or_cyclic,
 COUNTIF(r.incoming.w=r.supporting.w OR r.incoming.source_updated_at_us IS NULL OR r.supporting.source_updated_at_us IS NULL) AS invalid_witness,
 COUNTIF(NULLIF(TRIM(r.explanation),'') IS NULL) AS missing_explanation,
 COUNTIF(r.retires_published_ref) AS retires_published_ref
FROM lm_transport r LEFT JOIN lm_transport link ON link.source=r.target
