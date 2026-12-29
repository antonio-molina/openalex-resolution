SELECT COUNT(*) AS positions,COUNT(DISTINCT TO_JSON_STRING(STRUCT(w,k,ts))) AS unique_positions,
 COUNTIF(result='newly_established') AS added,
 COUNTIF(result='newly_established' AND (control_state!='provisional' OR held
  OR best.target IS NULL OR best.target=control_ref OR best.verdict!='eligible'
  OR ARRAY_LENGTH(best.witnesses)=0)) AS invalid_additions,
 COUNTIF(result='unchanged_already_established' AND control_state!='grouped') AS invalid_controls
FROM ef_joint
