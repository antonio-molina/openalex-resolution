SELECT CONCAT('https://openalex.org/W',CAST(d.w AS STRING)) AS work_id,
       FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',d.ts,'UTC') AS source_updated_at,
       d.k AS author_offset,d.seed AS openalex_author_number,d.y AS publication_year,d.profile_ref,
       d.name_operation,r.authors[OFFSET(d.k)].name AS raw_name,
       p.authors[OFFSET(d.witness.k)].name AS peer_raw_name,
       CONCAT('https://openalex.org/W',CAST(d.witness.w AS STRING)) AS peer_work_id,
       FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',d.witness.ts,'UTC') AS peer_source_updated_at,
       d.witness.k AS peer_author_offset,
       (SELECT REGEXP_REPLACE(x.raw,r'[\w.+-]+@[\w.-]+','')
        FROM UNNEST(a.authors[OFFSET(d.k)].affiliations) x WHERE x.ordinal=d.affiliation_offset) AS raw_affiliation,
       (SELECT REGEXP_REPLACE(x.raw,r'[\w.+-]+@[\w.-]+','')
        FROM UNNEST(b.authors[OFFSET(d.witness.k)].affiliations) x
        WHERE x.ordinal=d.witness.affiliation_offset) AS peer_raw_affiliation,
       d.explanation
FROM p2_review_sample d
JOIN __RAW_CORE__ r ON r.w=d.w
JOIN __RAW_CORE__ p ON p.w=d.witness.w
JOIN p2_raw_aff a ON a.w=d.w AND a.ts=d.ts
JOIN p2_raw_aff b ON b.w=d.witness.w AND b.ts=d.witness.ts
ORDER BY publication_year DESC,name_operation,work_id,author_offset
