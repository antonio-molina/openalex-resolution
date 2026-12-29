SELECT d.reason,d.work_num,d.author_offset,FORMAT_DATE('%F',s.publication_date) AS publication_date,
 d.raw,d.raw_offsets,d.linked_offsets,d.candidates,d.proposal,i.display_name AS proposed_institution
FROM affiliation_decisions d JOIN scope_work s USING(work_num)
LEFT JOIN (SELECT id,ANY_VALUE(display_name) AS display_name FROM institution_catalog GROUP BY id) i ON d.proposal=i.id
QUALIFY ROW_NUMBER() OVER(PARTITION BY reason ORDER BY FARM_FINGERPRINT(CONCAT(CAST(d.work_num AS STRING),'|',CAST(d.author_offset AS STRING))),
 d.work_num,d.author_offset,d.raw)<9
