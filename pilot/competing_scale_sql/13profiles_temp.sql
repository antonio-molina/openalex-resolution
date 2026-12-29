CREATE TEMP TABLE broader_profiles AS
SELECT g.profile_ref,g.orcid,g.authorships,g.canonical_name,g.works,g.first_year,g.last_year,g.aliases_json
FROM (SELECT DISTINCT c.profile_ref FROM broader_contests,UNNEST(candidates) c) r
JOIN `__BASE__.group_profiles` g USING(profile_ref)
