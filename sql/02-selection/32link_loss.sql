WITH occurrences AS (
 SELECT w.id, w.updated_date=c.chosen_ts latest, k, j, u.element inst
 FROM `singular-ally-404614.openalex_sept26.works_raw` w JOIN exception_test c ON c.id=w.id
 CROSS JOIN UNNEST(w.authorships.list) a WITH OFFSET k
 CROSS JOIN UNNEST(a.element.affiliations.list) f WITH OFFSET j
 CROSS JOIN UNNEST(f.element.institution_ids.list) u
 WHERE c.candidate AND c.links_changed AND NULLIF(TRIM(u.element),'') IS NOT NULL
), differences AS (
 SELECT id,k,j,inst,COUNTIF(latest)-COUNTIF(NOT latest) delta FROM occurrences GROUP BY id,k,j,inst
), per_id AS (
 SELECT id,SUM(GREATEST(-delta,0)) lost,SUM(GREATEST(delta,0)) added FROM differences GROUP BY id
)
SELECT COUNT(*) changed,COUNTIF(lost>0) lost_at_offset,COUNTIF(added>0) added_at_offset,
 COUNTIF(lost>0 AND NOT fewer_links) losses_without_net_drop,
 COUNTIF(IFNULL(lost,0)=0 AND IFNULL(added,0)=0) same_nonblank_multiset,
 SUM(lost) removed_links,SUM(added) added_links,COUNTIF(txt_changed) text_changed
FROM exception_test LEFT JOIN per_id USING(id) WHERE candidate AND links_changed
