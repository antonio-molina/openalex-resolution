SELECT
 (SELECT COUNT(*) FROM sampled_seeds) AS seeds,
 (SELECT SUM(n) FROM sampled_seeds) AS expected,
 (SELECT COUNT(*) FROM sampled_positions) AS positions,
 (SELECT COUNT(*) FROM (SELECT DISTINCT w,k,ts FROM sampled_positions)) AS distinct_positions,
 (SELECT COUNTIF(held) FROM sampled_positions) AS held,
 (SELECT COUNT(*) FROM sampled_works) AS works,
 (SELECT COUNT(*) FROM raw_names) AS name_works,
 (SELECT COUNT(*) FROM raw_affiliations) AS affiliation_works,
 (SELECT COUNT(*) FROM headers) AS header_works,
 (SELECT COUNT(*) FROM sampled_positions p LEFT JOIN profile_sizes b USING(profile_ref) WHERE b.profile_ref IS NULL) AS missing_sizes,
 (SELECT COUNT(*) FROM sampled_works sw JOIN raw_names n USING(w) JOIN raw_affiliations a USING(w)
  WHERE ARRAY_LENGTH(n.authors)!=sw.n OR ARRAY_LENGTH(a.affiliations)!=sw.n) AS offset_errors
