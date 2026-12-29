SELECT COUNT(*) AS corrections, COUNTIF(c.effective_orcid IS NOT NULL OR c.raw_orcid IS DISTINCT FROM a.raw_orcid
  OR c.reported_orcid IS DISTINCT FROM a.reported_orcid) AS invalid
FROM `__DEST__.orcid_corrections` c FULL JOIN `__BASE__.orcid_corrections` a
USING(work_id,source_updated_at,author_offset)
