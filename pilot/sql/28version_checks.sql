WITH relevant AS (
 SELECT h.id,h.ts,h.latest,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT raw_name,raw_orcid FROM UNNEST(authors) WITH OFFSET idx ORDER BY idx)) raw_seq,
 TO_JSON_STRING(ARRAY(SELECT AS STRUCT seed FROM UNNEST(authors) WITH OFFSET idx ORDER BY idx)) seed_seq
 FROM history h JOIN byline USING(id,ts) WHERE id IN (SELECT id FROM focus)
), arrays AS (
 SELECT id,ts,TO_JSON_STRING(ARRAY_AGG(STRUCT(affs) ORDER BY k)) aff_seq,
 TO_JSON_STRING(ARRAY_AGG(STRUCT(institutions) ORDER BY k)) inst_seq
 FROM strings JOIN mappings USING(id,ts,k) GROUP BY id,ts
)
SELECT id,COUNT(*) versions,COUNT(DISTINCT raw_seq)>1 raw_change,COUNT(DISTINCT seed_seq)>1 seed_change,
 COUNT(DISTINCT IFNULL(aff_seq,'[]'))>1 aff_change,COUNT(DISTINCT IFNULL(inst_seq,'[]'))>1 inst_change
FROM relevant LEFT JOIN arrays USING(id,ts)
GROUP BY id ORDER BY id
