WITH post AS (
 SELECT COUNT(*) AS active_profiles,SUM(n) AS bylines,COUNTIF(state='provisional') AS provisional_profiles,
 SUM(IF(state='provisional',n,0)) AS provisional_bylines,COUNTIF(state='grouped') AS established_profiles,
 SUM(IF(state='grouped',n,0)) AS established_bylines,
 COUNTIF(account_count>1 OR n!=works OR states!=1 OR (changed>0 AND n!=papers)) AS structural_conflicts
 FROM os_final_profiles
), baseline AS (
 SELECT COUNT(*) AS profiles,SUM(n) AS bylines,COUNTIF(state='provisional') AS provisionals FROM ar_p00
), aliases AS (
 SELECT COUNT(*) AS retired_refs,COUNT(DISTINCT r.source) AS unique_sources,
 COUNTIF(f.ref IS NULL OR src.ref IS NOT NULL OR r.source=r.target) AS invalid,
 COUNTIF(r.reason='established_profile_merge') AS retired_established
 FROM os_combined_retired r LEFT JOIN os_final_profiles f ON f.ref=r.target
 LEFT JOIN os_final_profiles src ON src.ref=r.source
), whole AS (
 SELECT COUNT(*) AS whole_merges,SUM(source_n) AS whole_moved_bylines,
 IFNULL(SUM(IF(source_state='provisional' AND target_state='grouped',source_n,0)),0) AS whole_new_established
 FROM ar_y01
), composed AS (
 SELECT COUNTIF(f.n!=f.papers) AS repeated_papers_in_merged_profiles
 FROM (SELECT DISTINCT target FROM os_combined_retired) d JOIN os_final_profiles f ON f.ref=d.target
), separation_lineage AS (
 SELECT COUNTIF(COALESCE(a.target,v.a)=COALESCE(b.target,v.b)) AS whole_reference_separation_conflicts
 FROM ar_manual v LEFT JOIN os_combined_retired a ON a.source=v.a LEFT JOIN os_combined_retired b ON b.source=v.b
), partial AS (
 SELECT COUNT(*) AS attachments,COUNTIF(rule='same_effective_orcid') AS orcid_attachments,
 COUNTIF(explanation IS NULL OR ARRAY_LENGTH(witnesses)=0) AS invalid_attachments FROM os_attachments
)
SELECT p.*,b.profiles AS before_profiles,b.bylines AS before_bylines,b.provisionals AS before_provisional_profiles,
 a.*,w.*,t.*,c.*,s.* FROM post p CROSS JOIN baseline b CROSS JOIN aliases a CROSS JOIN whole w CROSS JOIN partial t
 CROSS JOIN composed c CROSS JOIN separation_lineage s
