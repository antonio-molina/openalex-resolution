WITH collaborators AS (
 SELECT u.id,ARRAY_AGG(STRUCT(k,block,frequency) ORDER BY k LIMIT 31) team
 FROM universe u WHERE u.id IN (SELECT id FROM focus) GROUP BY u.id
), accounts AS (
 SELECT compact,COUNT(*) account_n,COUNT(DISTINCT block) account_names,
 COUNT(DISTINCT seed) account_seeds,COUNT(*)>COUNT(DISTINCT id) repeated_account
 FROM universe WHERE compact IN (SELECT compact FROM focus WHERE compact!='')
 GROUP BY compact
), seeds AS (
 SELECT seed,COUNT(*) seed_n,COUNT(DISTINCT block) seed_names,COUNT(DISTINCT compact) seed_accounts
 FROM universe WHERE seed IN (SELECT seed FROM focus) GROUP BY seed
)
SELECT f.*, h.n,h.flag,h.kind,h.topic,h.venue,h.doi,h.pub,account_n,account_names,account_seeds,repeated_account,
 seed_n,seed_names,seed_accounts,
 ARRAY(SELECT AS STRUCT t.block,t.frequency FROM UNNEST(team) t
 WHERE h.n<=30 AND t.k!=f.k AND t.block!=f.block ORDER BY t.k) collaborators
FROM focus f JOIN history h USING(id,ts) JOIN collaborators USING(id)
LEFT JOIN accounts USING(compact) LEFT JOIN seeds USING(seed)
ORDER BY block,id,k
