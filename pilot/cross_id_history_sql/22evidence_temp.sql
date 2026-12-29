CREATE TEMP TABLE xhist_evidence AS
SELECT TO_JSON_STRING(STRUCT(p.w,p.k,p.ts,p.ref,p.state,p.account,p.explicit_hold,s.n,s.y,s.doi,
 t.title,t.publication_date,t.topic,t.topic_family,z.seeds[SAFE_OFFSET(p.k)] AS seed,
 n.names[SAFE_OFFSET(p.k)] AS raw_name,a.affiliations[SAFE_OFFSET(p.k)].raw AS raw_affiliations,
 ARRAY(SELECT AS STRUCT u.block,u.frequency FROM UNNEST(team.members) u WHERE u.k!=p.k ORDER BY u.k) AS collaborators
 )) AS payload
FROM xhist_positions p JOIN `__SCOPE__` s USING(w,ts)
JOIN xhist_works t USING(w,ts)
JOIN xhist_seeds z USING(w,ts)
JOIN `__NAMES__` n USING(w) JOIN `__AFFILIATIONS__` a USING(w)
LEFT JOIN `__TEAMS__` team USING(w)
