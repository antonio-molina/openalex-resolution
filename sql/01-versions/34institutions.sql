WITH seqs AS (
 SELECT id,updated_date ts,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT
    ARRAY(SELECT AS STRUCT i.element.id FROM UNNEST(a.element.institutions.list) i WITH OFFSET j ORDER BY j) AS institutions
    FROM UNNEST(authorships.list) a WITH OFFSET k ORDER BY k)) AS ids_seq
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM pairs)
), flags AS (
 SELECT id,COUNT(DISTINCT ids_seq)>1 AS changed FROM seqs GROUP BY id
)
SELECT NOT(raw_changed OR aff_changed OR seed_changed OR title_changed OR sensitive OR doi_change OR source_change OR date_change OR kind_change OR creation_change OR para_change OR count_error)
 AND old_in AND new_in AND old_reason='direct' AND new_reason='direct' AS stable_before_institutions,
 COUNT(*) ids,COUNTIF(changed) institution_seq_changes,COUNTIF(NOT changed) institution_seq_same
FROM flags JOIN audit USING(id) GROUP BY stable_before_institutions ORDER BY ids DESC
