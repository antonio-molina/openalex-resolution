CREATE TEMP TABLE po_merge_pairs AS
SELECT DISTINCT a,b FROM po_merge_cohorts c,UNNEST(c.targets) a,UNNEST(c.targets) b
WHERE a<b AND c.target_count<=24
