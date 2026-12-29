CREATE TEMP TABLE update_account_plan AS
WITH observed AS (
 SELECT account,COUNTIF(status='eligible_occurrence') AS targets,
 LOGICAL_OR(identity_hold) AS identity_hold,
 LOGICAL_OR(profile IS NOT NULL) AS has_group,
 ARRAY_AGG(DISTINCT profile IGNORE NULLS ORDER BY profile LIMIT 2) AS observed_refs
 FROM update_occurrences
 GROUP BY account
), duplicate_accounts AS (
 SELECT DISTINCT compact FROM update_duplicate_accounts
)
SELECT o.account,o.targets,a.names AS observed_names,a.distinct_names,c.refs AS anchor_refs,c.anchor,
 ARRAY(SELECT DISTINCT name FROM UNNEST(ARRAY_CONCAT(a.names,IFNULL(c.anchor.names,[]))) name
       WHERE name IS NOT NULL ORDER BY name) AS all_names,
 CASE WHEN o.identity_hold THEN 'protected_account_evidence'
      WHEN a.works<a.positions THEN 'account_repeated_on_work'
      WHEN d.compact IS NOT NULL THEN 'account_repeated_on_doi'
      WHEN o.targets=0 THEN 'no_eligible_unresolved_positions'
      WHEN a.unnamed>0 OR a.distinct_names=0 THEN 'missing_account_name'
      WHEN a.distinct_names>8 THEN 'too_many_name_forms'
      WHEN c.refs>1 THEN 'multiple_published_references'
      WHEN c.refs=1 AND NOT c.anchor.active THEN 'existing_profile_held'
      WHEN o.has_group AND (c.refs IS NULL
           OR EXISTS(SELECT 1 FROM UNNEST(observed_refs) ref WHERE ref IS DISTINCT FROM c.anchor.ref))
        THEN 'existing_reference_conflict'
      WHEN c.refs IS NULL AND o.targets<2 THEN 'single_eligible_author_position'
      WHEN c.refs=1 THEN 'check_existing_profile_names'
      ELSE 'check_new_profile_names' END AS stage
FROM observed o JOIN rule_accounts a ON a.compact=o.account
LEFT JOIN update_anchor_catalog c USING(account)
LEFT JOIN duplicate_accounts d ON d.compact=o.account
