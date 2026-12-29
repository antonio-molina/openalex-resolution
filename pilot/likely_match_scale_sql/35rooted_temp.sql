CREATE TEMP TABLE lm_rooted AS
WITH proposed AS (
 SELECT a.source,a.best.target AS target,a.best,a.runner
 FROM lm_preferred a LEFT JOIN lm_preferred peer ON a.best.target=peer.source AND peer.plausible_order
 WHERE a.plausible_order AND (peer.source IS NULL OR
  (peer.best.target=a.source AND
    (a.best.target_n>a.best.source_n OR (a.best.target_n=a.best.source_n AND
       (a.best.target_state='grouped' AND a.best.source_state='provisional' OR
        a.best.target_state=a.best.source_state AND a.best.target<a.source)))))
), reserved_cores AS (
 SELECT DISTINCT target FROM proposed
)
SELECT p.* FROM proposed p LEFT JOIN reserved_cores e ON e.target=p.source
WHERE e.target IS NULL
