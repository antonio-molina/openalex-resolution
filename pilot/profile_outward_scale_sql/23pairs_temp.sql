CREATE TEMP TABLE os_pairs AS
SELECT DISTINCT a,b FROM os_cohorts,UNNEST(targets) a,UNNEST(targets) b
WHERE target_count<=128 AND a<b
