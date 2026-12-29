CREATE TEMP TABLE lm_links AS
SELECT a.source,a.best.target AS target,a.best.score,
 IF(a.best.same_id AND a.best.witness.l.seed=a.best.witness.r.seed,a.best.witness.l.seed,NULL) AS shared_seed,
 IF(a.best.same_account AND a.best.source_account=a.best.target_account,a.best.source_account,NULL) AS shared_account,
 a.best.team AND a.best.aff AS independent_context
FROM lm_preferred a LEFT JOIN lm_preferred b ON b.source=a.best.target AND b.plausible_order
WHERE a.plausible_order AND (b.source IS NULL OR b.best.target!=a.source OR
 (a.best.target_state='grouped' AND a.best.source_state='provisional') OR
 (a.best.target_state=a.best.source_state AND
    (a.best.target_n>a.best.source_n OR (a.best.target_n=a.best.source_n AND a.best.target<a.source))))
