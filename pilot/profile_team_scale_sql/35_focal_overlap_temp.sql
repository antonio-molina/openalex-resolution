CREATE TEMP TABLE ct_focal_overlap AS
SELECT DISTINCT c.source,c.target
FROM ct_ranked_input c
JOIN ct_histories s ON s.profile_ref=c.source
JOIN ct_histories t ON t.profile_ref=c.target AND (t.w=s.w OR t.paper=s.paper)
WHERE c.status IN ('eligible','orcid_conflict')
