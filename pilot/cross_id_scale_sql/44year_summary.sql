SELECT h.year,
 COUNTIF(p.pending) AS eligible_pending,COUNTIF(p.state='provisional') AS provisional,
 COUNTIF(d.w IS NOT NULL AND NOT d.batch_collision) AS proposed_attachments
FROM xid_positions p JOIN xid_headers h USING(w)
LEFT JOIN xid_draft d USING(w,k)
GROUP BY h.year ORDER BY h.year DESC
