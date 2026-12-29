CREATE TEMP TABLE lm_paths AS
WITH walked AS (
 SELECT a.source,a.target AS direct_target,
  COALESCE(d.target,c.target,b.target,a.target) AS root,
  ARRAY(SELECT x FROM UNNEST([a.source,b.source,c.source,d.source]) x WHERE x IS NOT NULL) AS path,
  terminal.source IS NULL AS reached_root,
  (a.shared_seed IS NOT NULL
    AND (b.source IS NULL OR a.shared_seed=b.shared_seed)
    AND (c.source IS NULL OR a.shared_seed=c.shared_seed)
    AND (d.source IS NULL OR a.shared_seed=d.shared_seed)) AS seed_chain,
  (a.shared_account IS NOT NULL
    AND (b.source IS NULL OR a.shared_account=b.shared_account)
    AND (c.source IS NULL OR a.shared_account=c.shared_account)
    AND (d.source IS NULL OR a.shared_account=d.shared_account)) AS account_chain,
  (a.independent_context AND (b.source IS NULL OR b.independent_context)
    AND (c.source IS NULL OR c.independent_context)
    AND (d.source IS NULL OR d.independent_context)) AS contextual_chain
 FROM lm_links a
 LEFT JOIN lm_links b ON b.source=a.target
 LEFT JOIN lm_links c ON c.source=b.target
 LEFT JOIN lm_links d ON d.source=c.target
 LEFT JOIN lm_links terminal ON terminal.source=COALESCE(d.target,c.target,b.target,a.target)
)
SELECT *,ARRAY_LENGTH(path) AS hops
FROM walked
WHERE reached_root AND root NOT IN UNNEST(path)
 AND (ARRAY_LENGTH(path)=1 OR seed_chain OR account_chain OR contextual_chain)
