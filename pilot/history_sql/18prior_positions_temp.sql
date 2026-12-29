CREATE TEMP TABLE prior_positions AS
WITH positioned AS (
 SELECT w.release_year,w.work_id AS id,w.source_updated_at AS ts,k,
 NULLIF(TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(b.raw_name,NFKC),r'\s+',' ')),'') block,
 REGEXP_REPLACE(REGEXP_REPLACE(UPPER(TRIM(b.raw_orcid)),r'^HTTPS?://(WWW\.)?ORCID\.ORG/',''),r'[-\s]','') compact,
 SUBSTR(w.dispositions,k+1,1) code,
 IF(SUBSTR(w.dispositions,k+1,1) IN ('P','X'),
 UPPER(SUBSTR(w.group_refs_hex,64*(k+1-LENGTH(REGEXP_REPLACE(SUBSTR(w.dispositions,1,k+1),r'[PX]',''))-1)+1,64)),NULL) published_ref
 FROM published_work w
 JOIN byline v ON w.work_id=v.id AND w.source_updated_at=v.ts
 CROSS JOIN UNNEST(v.authors) b WITH OFFSET k
)
SELECT * FROM positioned
