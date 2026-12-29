WITH applied AS (SELECT profile_ref,COUNT(*) AS n FROM `__DEST__.established_attachments` GROUP BY profile_ref)
SELECT COUNT(*) AS profiles,SUM(d.n) AS attachments,
       COUNTIF(a.profile_ref IS NULL OR b.profile_ref IS NULL OR a.authorships IS DISTINCT FROM b.authorships+d.n
         OR a.canonical_name IS DISTINCT FROM b.canonical_name OR a.orcid IS DISTINCT FROM b.orcid) AS invalid
FROM applied d LEFT JOIN `__DEST__.group_profiles` a USING(profile_ref)
LEFT JOIN `__BASE__.group_profiles` b USING(profile_ref)
