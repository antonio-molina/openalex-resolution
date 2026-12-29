SELECT COUNT(*) AS profiles,SUM(authorships) AS memberships,MAX(authorships) AS largest_profile,
       COUNTIF(authorships>150) AS large_profiles,COUNTIF(orcid IS NOT NULL AND orcid!='') AS account_profiles
FROM broader_profiles
