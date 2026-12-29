CREATE TEMP TABLE p2_aff AS
WITH words AS (
 SELECT p.w,p.k,p.profile_state,p.profile_ref,p.seed,p.block,p.y,p.ts,entry.ordinal,
        REGEXP_EXTRACT_ALL(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(entry.raw,NFKC),
           r'[\w.+-]+@[\w.-]+',''),r'[\p{L}\p{Nl}\p{No}]+') AS tokens
 FROM p2_inventory p JOIN p2_seeds USING(seed) JOIN p2_raw_aff a USING(w,ts)
 LEFT JOIN p2_version_guards g ON p.w=g.w
 CROSS JOIN UNNEST(a.authors[OFFSET(p.k)].affiliations) entry
 WHERE p.gate='eligible' AND g.w IS NULL AND entry.raw IS NOT NULL
)
SELECT w,k,profile_state,profile_ref,seed,block,y,ts,
       SHA256(ARRAY_TO_STRING(tokens,' ')) AS affiliation_key,MIN(ordinal) AS affiliation_offset
FROM words WHERE ARRAY_LENGTH(tokens)>=4
GROUP BY w,k,profile_state,profile_ref,seed,block,y,ts,affiliation_key
