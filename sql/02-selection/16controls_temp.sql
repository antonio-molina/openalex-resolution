CREATE TEMP TABLE controls AS
WITH checks AS (
 SELECT t.*,a.raw_changed,a.seed_changed,f.aff_changed,i.inst_changed,d.title_changed,d.title_lost,
 a.name_delta,a.orcid_delta,f.aff_delta_count,
 old_count>new_count OR a.name_delta<0 OR a.orcid_delta<0 OR f.aff_delta_count<0 OR d.title_lost coverage_loss,
 a.n_old IS DISTINCT FROM old_count OR a.n_new IS DISTINCT FROM new_count OR f.id IS NULL OR d.id IS NULL
 OR i.versions IS DISTINCT FROM 2 OR i.lo IS DISTINCT FROM prior_ts OR i.hi IS DISTINCT FROM chosen_ts missing,
 doi_change OR date_change OR created_change OR type_change OR source_change OR para_change OR d.title_changed bib_change
 FROM trial t LEFT JOIN author_delta a USING(id) LEFT JOIN aff_delta f USING(id)
 LEFT JOIN title_delta d USING(id) LEFT JOIN inst_test i USING(id)
 WHERE copies=2
)
SELECT c.*,first_ok AND selected AND NOT(missing OR sensitive OR bib_change OR raw_changed OR aff_changed OR seed_changed OR inst_changed) candidate
FROM checks c
