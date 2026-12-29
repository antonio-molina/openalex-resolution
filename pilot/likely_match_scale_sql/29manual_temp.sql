CREATE TEMP TABLE lm_manual AS
WITH listed AS (
 SELECT a,b FROM UNNEST(__MANUAL__)
), identifiers AS (
 SELECT a AS original FROM listed UNION DISTINCT SELECT b FROM listed
), redirects AS (
 SELECT i.original,COALESCE(r.profile_ref,i.original) AS final
 FROM identifiers i LEFT JOIN `__RELEASE__.profile_redirects` r ON r.previous_ref=i.original
), existing_endpoints AS (
 SELECT DISTINCT c.case_id,c.side,p.ref
 FROM `__RELEASE__.multiple_orcid_holds` c JOIN lm_positions p
 ON c.work_id=CONCAT('https://openalex.org/W',p.w) AND c.author_offset=p.k AND c.source_updated_at=p.ts
), scoped_distinctions AS (
 SELECT LEAST(a.ref,b.ref) AS a,GREATEST(a.ref,b.ref) AS b
 FROM existing_endpoints a JOIN existing_endpoints b USING(case_id)
 WHERE a.side<b.side AND a.ref!=b.ref
)
SELECT DISTINCT x.final AS a,y.final AS b FROM listed l JOIN redirects x ON l.a=x.original JOIN redirects y ON l.b=y.original
WHERE x.final!=y.final
UNION DISTINCT SELECT a,b FROM scoped_distinctions
