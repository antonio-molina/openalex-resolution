SELECT 'same_name_distinct_accounts' category,COUNT(*) AS group_count,SUM(positions) positions,
 MAX(accounts) greatest_accounts,SUM(DIV(accounts*(accounts-1),2)) account_pairs FROM name_account_holds
UNION ALL
SELECT 'same_seed_distinct_accounts',COUNT(*),SUM(positions),MAX(accounts),
 SUM(DIV(accounts*(accounts-1),2)) FROM mixed_seed_holds
UNION ALL
SELECT 'same_account_name_or_occurrence_conflict',COUNT(*),SUM(n),NULL,NULL
FROM account_flags WHERE names!=1 OR missing_names>0 OR repeated_work
