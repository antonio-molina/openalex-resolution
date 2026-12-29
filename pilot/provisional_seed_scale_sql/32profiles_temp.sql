CREATE TEMP TABLE scale_profiles AS
WITH established_accounts AS (
 SELECT DISTINCT REPLACE(UPPER(orcid),'-','') AS account
 FROM `__BASE__.group_profiles` WHERE NULLIF(orcid,'') IS NOT NULL
), account_counts AS (
 SELECT reported_orcid,COUNT(*) AS account_profiles
 FROM scale_group_totals WHERE reported_orcid IS NOT NULL GROUP BY reported_orcid
)
SELECT UPPER(TO_HEX(g.profile_ref)) AS profile_ref,COALESCE(a.canonical_name,'Unknown author') AS canonical_name,
 IF(ac.account_profiles=1 AND p.account IS NULL,
    REGEXP_REPLACE(g.reported_orcid,r'^(....)(....)(....)(....)$',r'\1-\2-\3-\4'),NULL) AS orcid,
 'grouped' AS profile_state,GREATEST(g.last_year,2024) AS origin_slice_end,
 g.works,g.authorships,g.first_year,g.last_year,g.historical_authorships,g.authorships_2025,g.authorships_2026,
 y.by_year_json,COALESCE(a.aliases_json,'[]') AS aliases_json,'active' AS replay_review_state,
 g.reported_orcid
FROM scale_group_totals g JOIN scale_annual y USING(profile_ref) LEFT JOIN scale_aliases a USING(profile_ref)
LEFT JOIN account_counts ac USING(reported_orcid)
LEFT JOIN established_accounts p ON g.reported_orcid=p.account
