WITH counts AS (
 SELECT profile_ref,account,COUNT(*) AS claims FROM ct_histories
 WHERE account IS NOT NULL GROUP BY profile_ref,account
)
SELECT c.*,pa.state AS a_state,pb.state AS b_state,ac.claims AS a_claims,bc.claims AS b_claims
FROM ct_tie_public_panel c JOIN ct_profiles pa ON c.a=pa.profile_ref JOIN ct_profiles pb ON c.b=pb.profile_ref
JOIN counts ac ON ac.profile_ref=c.a AND ac.account=c.a_account
JOIN counts bc ON bc.profile_ref=c.b AND bc.account=c.b_account
ORDER BY peers DESC,pa.profile_ref,pb.profile_ref
