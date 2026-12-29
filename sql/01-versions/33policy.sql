WITH decisions AS (
 SELECT id,old_in,new_in,
 CASE WHEN count_error THEN 'count discrepancy'
 WHEN sensitive THEN 'notice or flag'
 WHEN NOT old_in AND NOT new_in THEN 'no timestamp match'
 WHEN NOT new_in THEN 'only older projected'
 WHEN NOT old_in THEN 'only newer projected'
 WHEN old_reason!='direct' OR new_reason!='direct' THEN 'eligibility exception'
 WHEN doi_change OR creation_change THEN 'DOI or creation timestamp'
 WHEN date_change OR kind_change OR source_change OR title_changed OR para_change THEN 'bibliographic change'
 WHEN raw_changed OR aff_changed THEN 'raw evidence change'
 WHEN seed_changed THEN 'seed assignment change'
 ELSE 'stable on checked fields' END reason
 FROM audit
)
SELECT reason,COUNT(*) ids,COUNTIF(old_in AND new_in) projected_twice
FROM decisions GROUP BY reason ORDER BY ids DESC
