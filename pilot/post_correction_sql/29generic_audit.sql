SELECT
 (SELECT COUNT(*) FROM corrected_generic_positions) AS witness_positions,
 (SELECT COUNT(*) FROM (__FEATURE_BUCKET_UNION__)) AS feature_buckets,
 (SELECT COUNTIF(positions>256 OR profiles>64) FROM (__FEATURE_BUCKET_UNION__)) AS oversized_feature_buckets,
 (SELECT COUNT(*) FROM corrected_generic_edges) AS generic_supported_comparisons
