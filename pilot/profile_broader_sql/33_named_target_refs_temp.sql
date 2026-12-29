CREATE TEMP TABLE bp_named_refs AS
SELECT DISTINCT p.ref,p.state,p.n,p.account,p.names,p.aliases,p.unique_papers
FROM `__PROFILES__` p JOIN (
 SELECT target AS ref FROM bp_named_routes UNION DISTINCT SELECT ref FROM bp_named_snapshot
) chosen USING(ref)
