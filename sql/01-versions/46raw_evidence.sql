WITH assessed AS (
 SELECT r.id,first_ok,last_ok,a.id IS NULL OR f.id IS NULL OR t.id IS NULL AS missing,
 a.raw_changed,a.bag_changed,a.seed_changed,f.aff_changed,t.title_changed,
 a.name_delta,a.orcid_delta,f.aff_delta_count,
 a.n_old>a.n_new OR a.name_delta<0 OR a.orcid_delta<0 OR f.aff_delta_count<0 OR t.title_lost loss,
 first_v.flag IS DISTINCT FROM last_v.flag OR IFNULL(first_v.flag OR last_v.flag OR first_v.kind='retraction' OR last_v.kind='retraction',FALSE) sensitive,
 a.n_old IS DISTINCT FROM first_v.positions OR a.n_new IS DISTINCT FROM last_v.positions count_issue,
 first_v.doi IS DISTINCT FROM last_v.doi OR first_v.created IS DISTINCT FROM last_v.created OR
 first_v.kind IS DISTINCT FROM last_v.kind OR first_v.sid IS DISTINCT FROM last_v.sid OR
 first_v.src IS DISTINCT FROM last_v.src OR first_v.pub IS DISTINCT FROM last_v.pub OR first_v.para IS DISTINCT FROM last_v.para metadata_change
 FROM ordered_raw r LEFT JOIN author_delta a USING(id) LEFT JOIN aff_delta f USING(id) LEFT JOIN title_delta t USING(id)
 WHERE copies=2 AND (first_ok OR last_ok)
)
SELECT first_ok,last_ok,COUNT(*) ids,COUNTIF(missing) missing,COUNTIF(count_issue) count_issue,
 COUNTIF(loss) loss,COUNTIF(raw_changed) names_or_orcids,COUNTIF(raw_changed AND NOT bag_changed) reordered,
 COUNTIF(seed_changed AND NOT raw_changed) seed_change_same_raw, COUNTIF(aff_changed) affiliations,
 COUNTIF(aff_delta_count<0) less_aff, COUNTIF(orcid_delta<0) less_orcid, COUNTIF(title_changed) titles,
 COUNTIF(sensitive) sensitive,
 COUNTIF(first_ok AND last_ok AND NOT(missing OR sensitive OR metadata_change OR count_issue OR raw_changed OR seed_changed OR aff_changed OR title_changed)) stable_pre_institutions
FROM assessed GROUP BY first_ok,last_ok ORDER BY ids DESC
