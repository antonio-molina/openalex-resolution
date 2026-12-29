CREATE TEMP TABLE m_aff AS
WITH candidates AS (
 SELECT w1 AS w,k1 AS k FROM m_pairs UNION DISTINCT SELECT w2,k2 FROM m_pairs
), tokens AS (
 SELECT c.w,c.k,s.ordinal AS i,
   REGEXP_EXTRACT_ALL(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(s.raw,NFKC),
    r'[\w.+-]+@[\w.-]+',''),r'[\p{L}]+') AS parts
 FROM candidates c JOIN m_pair_works p USING(w) JOIN m_aff_versions v USING(w,ts)
 CROSS JOIN UNNEST(v.authors[OFFSET(c.k)].strings) s
)
SELECT w,k,ARRAY_AGG(STRUCT(i,ARRAY_TO_STRING(parts,' ') AS exact,
       ARRAY(SELECT ARRAY_TO_STRING(ARRAY_SLICE(parts,j,j+4),' ')
        FROM UNNEST(GENERATE_ARRAY(0,ARRAY_LENGTH(parts)-5)) j) AS phrases) ORDER BY i) AS affs
FROM tokens WHERE ARRAY_LENGTH(parts)>=4 GROUP BY w,k
