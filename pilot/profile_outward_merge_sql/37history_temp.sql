CREATE TEMP TABLE po_merge_history AS
SELECT p.*,f.seed,f.doi,f.institutions,f.coauthors,h.year,h.topic,h.subfield
FROM po_merge_positions p JOIN `__FEATURES__` f USING(w,k,ts) JOIN `__WORKS__` h USING(w,ts)
