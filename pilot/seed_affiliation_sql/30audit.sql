WITH validated AS (
 SELECT d.*,
        t.profile_state AS source_state,t.gate AS target_gate,t.seed AS target_seed,
        t.profile_ref AS source_ref,t.ts AS source_ts,t.doi AS target_doi,
        p.profile_state AS anchor_state,p.gate AS anchor_gate,p.seed AS anchor_seed,
        p.profile_ref AS anchor_ref,p.ts AS anchor_ts,p.doi AS anchor_doi,
        x.affiliation_key AS target_affiliation_key,z.affiliation_key AS anchor_affiliation_key,
        n.name_operation AS reproduced_name_operation,vg.w AS guarded_target,pg.w AS guarded_anchor
 FROM p2_delta d LEFT JOIN p2_inventory t ON t.w=d.w AND t.k=d.k
 LEFT JOIN p2_inventory p ON p.w=d.witness.w AND p.k=d.witness.k
 LEFT JOIN p2_aff x ON x.w=d.w AND x.k=d.k AND x.affiliation_key=d.affiliation_key
      AND x.affiliation_offset=d.affiliation_offset
 LEFT JOIN p2_aff z ON z.w=d.witness.w AND z.k=d.witness.k AND z.affiliation_key=d.affiliation_key
      AND z.affiliation_offset=d.witness.affiliation_offset
 LEFT JOIN p2_compatible_names n ON n.target_name=t.block AND n.peer_name=p.block
 LEFT JOIN p2_version_guards vg ON vg.w=d.w LEFT JOIN p2_version_guards pg ON pg.w=d.witness.w
)
SELECT COUNT(*) AS proposed,
       COUNT(DISTINCT TO_JSON_STRING(STRUCT(w,ts,k))) AS unique_positions,
       COUNT(DISTINCT profile_ref) AS profiles_touched,
       COUNTIF(source_state IS DISTINCT FROM 'unresolved' OR target_gate IS DISTINCT FROM 'eligible'
         OR source_ref IS DISTINCT FROM previous_profile_ref OR source_ref=profile_ref OR source_ts IS DISTINCT FROM ts
         OR target_seed IS DISTINCT FROM seed OR seed=0 OR guarded_target IS NOT NULL) AS invalid_source,
       COUNTIF(anchor_state IS DISTINCT FROM 'grouped' OR anchor_gate IS DISTINCT FROM 'eligible'
         OR anchor_ref IS DISTINCT FROM profile_ref OR anchor_ts IS DISTINCT FROM witness.ts
         OR anchor_seed IS DISTINCT FROM seed OR guarded_anchor IS NOT NULL) AS invalid_anchor,
       COUNTIF(reproduced_name_operation IS DISTINCT FROM name_operation
         OR target_affiliation_key IS DISTINCT FROM affiliation_key OR anchor_affiliation_key IS DISTINCT FROM affiliation_key
         OR w=witness.w OR target_doi=anchor_doi OR explanation IS NULL OR TRIM(explanation)='') AS invalid_evidence
FROM validated
