CREATE TEMP TABLE ct_ranked AS
SELECT c.* REPLACE(IF(p.source IS NULL,c.status,'same_paper_overlap') AS status)
FROM ct_ranked_input c LEFT JOIN ct_focal_overlap p USING(source,target)
