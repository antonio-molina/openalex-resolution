WITH evidence AS (
 SELECT c.* EXCEPT(source_version),TIMESTAMP(c.source_version) AS source_updated_at,
   r.authorships.list[SAFE_OFFSET(c.author_offset)].element.raw_orcid AS raw_orcid,
   r.authorships.list[SAFE_OFFSET(c.author_offset)].element.raw_author_name AS source_raw_name
 FROM `__DEST__.approved_orcid_corrections` c
 JOIN `__RAW__` r ON r.id=c.work_id AND r.updated_date=TIMESTAMP(c.source_version)
)
SELECT * EXCEPT(source_raw_name),CAST(NULL AS STRING) AS effective_orcid
FROM evidence
WHERE source_raw_name=wrong_raw_name
 AND REGEXP_REPLACE(REGEXP_REPLACE(UPPER(TRIM(raw_orcid)),r'^HTTPS?://(WWW\.)?ORCID\.ORG/',''),r'[-\s]','')
   =REPLACE(reported_orcid,'-','')
