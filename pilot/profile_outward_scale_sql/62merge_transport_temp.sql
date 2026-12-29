CREATE TEMP TABLE os_merge_transport AS
SELECT source,target,a,b,decision AS rule,explanation,recurring_aff,recurring_team,
 ARRAY(SELECT AS STRUCT w.kind,w.common_topic,
   STRUCT(w.l.w,w.l.k,UNIX_MICROS(w.l.ts) AS source_updated_at_us) AS left_paper,
   STRUCT(w.h.w,w.h.k,UNIX_MICROS(w.h.ts) AS source_updated_at_us) AS right_paper FROM UNNEST(witnesses) w) AS witnesses
FROM os_merges
