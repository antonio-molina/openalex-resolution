WITH papers AS (
 SELECT w,ts,r.title,r.publication_date AS published
 FROM (SELECT DISTINCT w,ts FROM missed_pilot_evidence) e
 JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',CAST(e.w AS STRING)) AND r.updated_date=e.ts
)
SELECT e.ref,ANY_VALUE(e.current_state) AS state,MAX(e.profile_size) AS size,
 LOGICAL_OR(e.missing_profile OR e.held OR e.multi_held) AS held,
 ARRAY_AGG(STRUCT(e.w,e.k,e.ts,e.y,e.doi,e.seed,e.account,e.block,e.corrected,e.repeated,e.explicit_hold,
                  e.raw_name,e.affiliations,e.team,p.title,p.published) ORDER BY p.published DESC,e.w,e.k) AS members
FROM missed_pilot_evidence e LEFT JOIN papers p USING(w,ts)
GROUP BY e.ref ORDER BY e.ref
