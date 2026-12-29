CREATE TEMP TABLE po_merge_candidate_routes AS
SELECT DISTINCT w,k,ts,source,target,TRUE AS direct FROM po_checked WHERE verdict='eligible'
UNION DISTINCT
SELECT w,k,ts,source,rival AS target,FALSE AS direct FROM po_merge_rivals
