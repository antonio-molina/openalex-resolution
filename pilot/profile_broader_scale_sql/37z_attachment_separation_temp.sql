CREATE TEMP TABLE os_attachment_separation AS
WITH arrivals AS (
 SELECT DISTINCT source,target FROM os_byline_paper_checks WHERE paper_result='eligible'
), conflicts AS (
 SELECT a.source AS a,b.source AS b,a.target
 FROM os_separations s JOIN arrivals a ON a.source=s.a
 JOIN arrivals b ON b.source=s.b AND a.target=b.target
)
SELECT a AS source,target FROM conflicts UNION DISTINCT SELECT b,target FROM conflicts
