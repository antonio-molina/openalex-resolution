SELECT COUNTIF(b.id IS NULL OR h.id IS NULL OR ARRAY_LENGTH(b.authors) IS DISTINCT FROM h.n) invalid,
 (SELECT COUNT(*) FROM universe) occurrences,
 (SELECT COUNTIF(block IS NULL) FROM universe) unnamed
FROM history h FULL JOIN (SELECT * FROM byline WHERE id IN (SELECT id FROM keys_in_scope)) b USING(id,ts)
