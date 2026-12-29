CREATE TEMP TABLE eq_account_payload AS
SELECT f.account,TO_JSON_STRING(STRUCT(f.account,ANY_VALUE(f.refs) AS refs,ANY_VALUE(f.postings) AS postings,
 'bridge_pilot' AS cohort,
 ARRAY_AGG(STRUCT(x.ref,h.state,h.n,x.n AS postings,h.members) ORDER BY x.ref) AS profiles)) AS payload
FROM eq_account_frame f CROSS JOIN UNNEST(f.indexed) x LEFT JOIN eq_account_histories h ON h.ref=x.ref
GROUP BY f.account
HAVING COUNTIF(h.ref IS NULL OR h.guarded OR h.accounts!=1 OR h.n>128 OR h.state!=x.state)=0
 AND SUM(h.n)<=4096
