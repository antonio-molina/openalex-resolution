CREATE TEMP TABLE corrected_account_edges AS
WITH selected AS (
 SELECT c.account,c.profile_ref,
  ARRAY_AGG(STRUCT(c.w,c.k,c.block) ORDER BY s.y DESC,c.w DESC,c.k LIMIT 1)[OFFSET(0)] AS witness
 FROM corrected_corpus c JOIN corrected_account_screen f USING(account) JOIN `__SCOPE__` s USING(w,ts)
 WHERE f.decision='compatible' AND f.profiles>1
 GROUP BY c.account,c.profile_ref
), grouped_accounts AS (
 SELECT account,ARRAY_AGG(STRUCT(profile_ref,witness) ORDER BY profile_ref) AS refs
 FROM selected GROUP BY account
)
SELECT l.profile_ref AS ref_a,r.profile_ref AS ref_b,account,
 l.witness AS left_witness,r.witness AS right_witness
FROM grouped_accounts CROSS JOIN UNNEST(refs) l CROSS JOIN UNNEST(refs) r WHERE l.profile_ref<r.profile_ref
