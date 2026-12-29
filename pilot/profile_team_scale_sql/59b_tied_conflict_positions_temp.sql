CREATE TEMP TABLE ct_tie_conflict_positions AS
WITH account_profiles AS (
 SELECT a AS profile_ref,a_account AS account FROM ct_tie_public_panel
 UNION DISTINCT SELECT b,b_account FROM ct_tie_public_panel
), account_bylines AS (
 SELECT p.w,p.k,p.ts,p.profile_ref,p.account
 FROM ct_histories p JOIN account_profiles USING(profile_ref,account)
 QUALIFY ROW_NUMBER() OVER(PARTITION BY profile_ref ORDER BY w DESC,k)<=4
)
SELECT * FROM account_bylines
UNION DISTINCT SELECT w,k,ts,a,source_account FROM ct_tie_public_panel
UNION DISTINCT SELECT qw,qk,qts,b,evidence_account FROM ct_tie_public_panel
