CREATE TEMP TABLE value_loss AS
WITH joined AS (
 SELECT c.id,n.ts=c.chosen_ts current_v,n.items names,f.items affs
 FROM controls c JOIN author_fields n USING(id) JOIN aff_fields f ON c.id=f.id AND f.ts=n.ts
), vals AS (
 SELECT id,current_v,v.field,v.val
 FROM joined j CROSS JOIN UNNEST(j.names) a WITH OFFSET k
 CROSS JOIN UNNEST([STRUCT('name' AS field,a.nm AS val),STRUCT('orcid',a.oc),
 STRUCT('bundle',TO_JSON_STRING(STRUCT(a.nm,a.oc,j.affs[SAFE_OFFSET(k)].affs AS affiliations)))]) v
 UNION ALL
 SELECT id,current_v,'affiliation',x.element
 FROM joined j CROSS JOIN UNNEST(j.affs) a CROSS JOIN UNNEST(a.affs) x
), counts AS (
 SELECT id,field,val,COUNTIF(NOT current_v) older,COUNTIF(current_v) newer
 FROM vals WHERE NULLIF(TRIM(val),'') IS NOT NULL GROUP BY id,field,val
)
SELECT id,
 SUM(IF(field='name',GREATEST(older-newer,0),0)) lost_names,
 SUM(IF(field='orcid',GREATEST(older-newer,0),0)) lost_orcids,
 SUM(IF(field='affiliation',GREATEST(older-newer,0),0)) lost_affs,
 SUM(IF(field='bundle',GREATEST(older-newer,0),0)) lost_bundles,
 SUM(IF(field='name',GREATEST(newer-older,0),0)) gained_names,
 SUM(IF(field='orcid',GREATEST(newer-older,0),0)) gained_orcids,
 SUM(IF(field='affiliation',GREATEST(newer-older,0),0)) gained_affs,
 SUM(IF(field='bundle',GREATEST(newer-older,0),0)) gained_bundles
FROM counts GROUP BY id
