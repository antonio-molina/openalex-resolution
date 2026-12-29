WITH cases AS (
 SELECT block,previous_ref,target,seed,topic,topic_basis,coauthor,signal,bylines,accepted,
  [source_witness] AS source_witnesses,[target_witness] AS target_witnesses,
  IF(accepted,explanation,'The proposed merge has overlapping work or DOI evidence.') AS explanation
 FROM eq_est_draft
 QUALIFY ROW_NUMBER() OVER(PARTITION BY accepted ORDER BY FARM_FINGERPRINT(previous_ref),previous_ref)<=100
)
SELECT TO_JSON_STRING(cases) AS payload FROM cases ORDER BY accepted DESC,previous_ref
