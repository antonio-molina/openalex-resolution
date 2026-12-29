SELECT d.* REPLACE(w.source_updated_at AS source_updated_at)
FROM `__DEST__.assignment_delta` d
JOIN `__BASE__.work_versions` w
  ON w.work_id=CONCAT('https://openalex.org/W',CAST(d.work_num AS STRING))
 AND (w.source_updated_at=d.source_updated_at
      OR TIMESTAMP_TRUNC(w.source_updated_at,SECOND)=d.source_updated_at)
 AND w.slice_end=GREATEST(2024,d.publication_year)
