CREATE TEMP TABLE os_preferred AS
SELECT w,k,ts,source,choices[OFFSET(0)] AS best,choices[SAFE_OFFSET(1)] AS runner,survivors,
 CASE WHEN survivors=1 OR (choices[OFFSET(0)].same_account AND NOT choices[SAFE_OFFSET(1)].same_account)
      OR (NOT choices[OFFSET(0)].same_account AND NOT choices[SAFE_OFFSET(1)].same_account
          AND choices[OFFSET(0)].score>=choices[SAFE_OFFSET(1)].score+3)
      THEN 'eligible' ELSE 'remaining_competing_established_profiles' END AS outcome
FROM os_surviving_choices
