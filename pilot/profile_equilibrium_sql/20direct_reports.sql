WITH cases AS (
 SELECT d.previous_ref,d.target,d.family,d.kind,d.signal,d.seed,d.bylines,d.accepted,
  d.source_witnesses,d.target_witnesses,
  IF(accepted,d.explanation,'The proposed assignment collides with existing membership or another incoming profile.') AS explanation
 FROM eq_direct_draft d
 QUALIFY ROW_NUMBER() OVER(PARTITION BY accepted ORDER BY FARM_FINGERPRINT(previous_ref),previous_ref)<=100
)
SELECT TO_JSON_STRING(cases) AS payload FROM cases ORDER BY accepted DESC,previous_ref
