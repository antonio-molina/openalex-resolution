CREATE TEMP TABLE m_clique_policy AS
WITH repeated_anchor AS (
 SELECT anchor_ref FROM m_cliques WHERE anchors=1 GROUP BY anchor_ref HAVING COUNT(*)>1
), targets AS (
 SELECT c.signature,c.anchor_ref,i.w,i.doi
 FROM m_cliques c JOIN m_neighborhoods n USING(signature) JOIN m_inventory i USING(w,k)
 WHERE c.anchors=1 AND i.role='target'
), protected_refs AS (
 SELECT DISTINCT anchor_ref FROM targets
), history AS (
 SELECT a.profile_ref,w.w,
        NULLIF(REGEXP_REPLACE(LOWER(TRIM(w.doi)),r'^https?://(dx\.)?doi\.org/',''),'') AS doi
 FROM `singular-ally-404614.openalex_resolution_sept26_orcid_2014_2026_v1.authorship_assignments` a
 JOIN protected_refs p ON p.anchor_ref=a.profile_ref
 JOIN work_scope w ON a.work_id=CONCAT('https://openalex.org/W',CAST(w.w AS STRING))
    AND a.source_updated_at=w.ts
), duplicates AS (
 SELECT t.signature FROM targets t JOIN history h ON h.profile_ref=t.anchor_ref AND t.w=h.w
 UNION DISTINCT
 SELECT t.signature FROM targets t JOIN history h ON h.profile_ref=t.anchor_ref AND t.doi=h.doi
)
SELECT c.*,
       CASE WHEN c.anchors>1 THEN 'competing_existing_profiles'
            WHEN r.anchor_ref IS NOT NULL THEN 'multiple_context_groups_for_profile'
            WHEN d.signature IS NOT NULL THEN 'work_or_doi_already_in_profile'
            ELSE 'accepted' END AS decision,
       COALESCE(c.anchor_ref,UPPER(TO_HEX(SHA256(TO_JSON_STRING(STRUCT(
         'no-orcid-profile-v1' AS policy,c.first_member.w AS w,c.first_member.ts AS ts,c.first_member.k AS k
       )))))) AS profile_ref
FROM m_cliques c LEFT JOIN repeated_anchor r USING(anchor_ref) LEFT JOIN duplicates d USING(signature)
