CREATE TEMP TABLE lm_path_edges AS
SELECT a.source,p.root AS target,
 (SELECT AS STRUCT a.best.* REPLACE(b.n AS target_n,b.state AS target_state,b.account AS target_account)) AS best,
 a.runner,p.direct_target,p.path,p.hops
FROM lm_paths p JOIN lm_preferred a USING(source) JOIN lm_profiles b ON b.ref=p.root
WHERE (a.best.source_state!='grouped' OR b.state='grouped' OR p.hops=1)
