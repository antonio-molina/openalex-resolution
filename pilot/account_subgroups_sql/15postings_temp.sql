CREATE TEMP TABLE indexed_postings AS
SELECT c.account,c.ref,ANY_VALUE(c.state) AS state,COUNT(*) AS positions,
 COUNTIF(c.explicit_hold OR c.repeated OR c.state='grouped_on_hold') AS guarded
FROM indexed_corpus c JOIN subgroup_panel p USING(account) GROUP BY c.account,c.ref
