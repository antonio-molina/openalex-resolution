WITH team AS (
 SELECT w,ARRAY_AGG(STRUCT(t.k,t.block,t.account,f.n AS frequency) ORDER BY k) AS members
 FROM exact_teams t JOIN team_frequencies f USING(block)
 WHERE t.account IS NOT NULL OR f.n<=64
 GROUP BY w
), repeats AS (
 SELECT w,seed,COUNT(*) AS occurrences FROM sampled_positions GROUP BY w,seed
)
SELECT p.w,p.k,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',p.ts,'UTC') AS ts,p.seed,p.profile_ref,
 p.repeated,p.held,p.account,b.profile_size,s.y,s.doi,s.n,h.title,h.publication_date,
 n.authors[OFFSET(p.k)].name AS raw_name,a.affiliations[OFFSET(p.k)].raw AS affiliations,
 ARRAY(SELECT IFNULL(x.name,'') FROM UNNEST(n.authors) x WITH OFFSET j ORDER BY j) AS byline_names,
 ARRAY(SELECT x FROM UNNEST(t.members) x WHERE x.k!=p.k ORDER BY x.k) AS team,
 r.occurrences AS repeated_seed_positions,
 f.size_band,f.has_account,f.population,f.n AS block_size
FROM sampled_positions p JOIN sampled_seeds f USING(seed) JOIN sampled_works s USING(w)
JOIN headers h USING(w) JOIN raw_names n USING(w) JOIN raw_affiliations a USING(w)
JOIN profile_sizes b USING(profile_ref) JOIN repeats r USING(w,seed) LEFT JOIN team t USING(w)
ORDER BY p.seed,p.w,p.k
