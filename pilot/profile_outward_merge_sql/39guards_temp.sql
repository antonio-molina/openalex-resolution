CREATE TEMP TABLE po_merge_guards AS
WITH history AS (
 SELECT ref,COUNT(*) AS n,COUNT(DISTINCT paper) AS papers,COUNT(DISTINCT w) AS works,
 COUNT(DISTINCT account) AS account_count,MAX(account) AS account,
 ARRAY_AGG(DISTINCT block IGNORE NULLS ORDER BY block LIMIT 17) AS names,
 LOGICAL_AND(profile_state='grouped') AS established
 FROM po_merge_history GROUP BY ref
), clashes AS (
 SELECT p.a,p.b,COUNT(*) AS overlaps,
 ARRAY_AGG(STRUCT(a.w,a.k,a.ts,b.w AS other_work,b.k AS other_offset,b.ts AS other_timestamp,a.paper)
   ORDER BY a.w,a.k,b.w,b.k LIMIT 5) AS overlap_witnesses
 FROM po_merge_pairs p JOIN po_merge_history a ON a.ref=p.a JOIN po_merge_history b ON b.ref=p.b
 AND (a.w=b.w OR a.paper=b.paper)
 GROUP BY p.a,p.b
)
SELECT p.*,a.n AS left_bylines,b.n AS right_bylines,a.account AS left_account,b.account AS right_account,
 a.names AS left_names,b.names AS right_names,IFNULL(c.overlaps,0) AS overlapping_positions,c.overlap_witnesses,
 CASE WHEN a.ref IS NULL OR b.ref IS NULL OR NOT a.established OR NOT b.established THEN 'incomplete_established_history'
 WHEN a.account_count>1 OR b.account_count>1 OR (a.account IS NOT NULL AND b.account IS NOT NULL AND a.account!=b.account)
   THEN 'conflicting_effective_orcids'
 WHEN a.n!=a.works OR b.n!=b.works OR a.n!=a.papers OR b.n!=b.papers OR c.overlaps>0
   THEN 'overlapping_paper_or_distinct_positions'
 WHEN s.a IS NOT NULL THEN 'verified_separation'
 WHEN ARRAY_LENGTH(a.names)>16 OR ARRAY_LENGTH(b.names)>16 THEN 'name_history_bound'
 WHEN likely_name_guard(TO_JSON_STRING(STRUCT(a.names AS a,b.names AS b)))!='compatible'
   THEN 'incompatible_or_unconfirmed_history_names'
 ELSE 'eligible' END AS guard
FROM po_merge_pairs p LEFT JOIN history a ON a.ref=p.a LEFT JOIN history b ON b.ref=p.b
LEFT JOIN clashes c ON c.a=p.a AND c.b=p.b LEFT JOIN po_merge_separations s ON s.a=p.a AND s.b=p.b
