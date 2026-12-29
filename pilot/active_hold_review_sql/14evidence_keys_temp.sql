CREATE TEMP TABLE hold_evidence_keys AS
WITH candidate AS (
 SELECT h.profile_ref,i.w,i.k,i.ts,i.account,i.block,i.repeated,TRUE AS member
 FROM hold_bylines h JOIN `__INVENTORY__` i USING(w,k,ts)
 UNION ALL
 SELECT h.profile_ref,i.w,i.k,i.ts,i.account,i.block,i.repeated,FALSE
 FROM `__INVENTORY__` i JOIN hold_profiles h USING(account)
)
SELECT profile_ref,w,k,ts,ANY_VALUE(account) AS account,ANY_VALUE(block) AS block,
       LOGICAL_OR(repeated) AS repeated,LOGICAL_OR(member) AS member
FROM candidate GROUP BY profile_ref,w,k,ts
