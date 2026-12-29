CREATE TEMP TABLE os_attachment_transport AS
SELECT w,k,UNIX_MICROS(ts) AS source_updated_at_us,source,target,witness_ref,rule,score,explanation,
 ARRAY(SELECT AS STRUCT p.w,p.k,UNIX_MICROS(p.ts) AS source_updated_at_us,p.account_hit,p.seed_hit,p.aff_hit,p.team_hit,p.nearby_aff,p.same_topic FROM UNNEST(witnesses) p) AS witnesses
FROM os_attachments
