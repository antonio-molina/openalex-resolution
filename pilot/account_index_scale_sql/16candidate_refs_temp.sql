CREATE TEMP TABLE indexed_candidate_refs AS
SELECT DISTINCT p.ref
FROM indexed_postings p JOIN indexed_frame f USING(account)
WHERE f.provisionals>0 AND f.refs BETWEEN 2 AND 128 AND f.positions<=1024 AND f.guarded=0
