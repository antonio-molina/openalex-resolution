CREATE TEMP TABLE corrected_corpus AS
WITH e AS (
 SELECT SAFE_CAST(REGEXP_EXTRACT(work_id,r'/W([0-9]+)$') AS INT64) AS w,
  author_offset AS k,source_updated_at AS ts,effective_orcid,TRUE AS excluded
 FROM `__BASE__.orcid_corrections`
), explicit AS (
 SELECT DISTINCT SAFE_CAST(REGEXP_EXTRACT(work_id,r'/W([0-9]+)$') AS INT64) AS w,
  author_offset AS k,source_updated_at AS ts,TRUE AS explicit_hold
 FROM `__BASE__.multiple_orcid_holds`
)
SELECT a.*,i.seed,i.block,i.full_name,i.repeated,
 IF(e.excluded,REPLACE(UPPER(e.effective_orcid),'-',''),i.account) AS account,
 IFNULL(e.excluded,FALSE) AS corrected,IFNULL(h.explicit_hold,FALSE) AS explicit_hold
FROM corrected_positions a JOIN `__INVENTORY__` i USING(w,k,ts)
LEFT JOIN e USING(w,k,ts) LEFT JOIN explicit h USING(w,k,ts)
