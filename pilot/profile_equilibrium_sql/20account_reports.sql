WITH additions AS (
 SELECT account,target,previous_ref,target_state,bylines,proof,explanation
 FROM eq_account_draft QUALIFY ROW_NUMBER() OVER(PARTITION BY target_state ORDER BY FARM_FINGERPRINT(previous_ref),previous_ref)<=50
), declined AS (
 SELECT account,JSON_VALUE(decision,'$.reason') AS reason
 FROM eq_account_decisions WHERE JSON_VALUE(decision,'$.reason')!='proposed'
 QUALIFY ROW_NUMBER() OVER(ORDER BY FARM_FINGERPRINT(account),account)<=50
)
SELECT 'merge' AS outcome,TO_JSON_STRING(additions) AS payload FROM additions
UNION ALL SELECT 'declined',TO_JSON_STRING(declined) FROM declined
