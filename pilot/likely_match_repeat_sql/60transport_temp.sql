CREATE TEMP TABLE lm_transport AS
SELECT r.source,r.target,r.target_state,r.rule,r.score,r.runner_score,r.explanation,
 r.witness.kind AS support,r.witness.signal,r.witness_profile,r.path_refs,r.hops,
 STRUCT(r.same_account,r.same_id,r.team,r.aff,r.common_topic,r.common_subfield,r.close_years) AS signals,
 STRUCT(r.witness.l.w AS w,r.witness.l.k AS k,UNIX_MICROS(r.witness.l.ts) AS source_updated_at_us) AS incoming,
 STRUCT(r.witness.r.w AS w,r.witness.r.k AS k,UNIX_MICROS(r.witness.r.ts) AS source_updated_at_us) AS supporting,
 old.ref IS NOT NULL AS retires_published_ref
FROM lm_routes r LEFT JOIN lm_initial old ON old.ref=r.source
