WITH direct_checks AS (
 SELECT a.w,a.k,a.ts,
 LOGICAL_OR(x.account_hit AND i.account IS NOT NULL AND p.account=i.account) AS shared_valid_account_witness
 FROM os_attachments a CROSS JOIN UNNEST(a.witnesses) x
 JOIN os_core i ON i.w=a.w AND i.k=a.k AND i.ts=a.ts
 JOIN os_core p ON p.w=x.w AND p.k=x.k AND p.ts=x.ts AND p.ref=a.witness_ref
 WHERE a.rule='same_effective_orcid'
 GROUP BY a.w,a.k,a.ts
)
SELECT COUNT(*) AS checked_exact_orcid,COUNTIF(NOT shared_valid_account_witness) AS invalid_exact_orcid FROM direct_checks
