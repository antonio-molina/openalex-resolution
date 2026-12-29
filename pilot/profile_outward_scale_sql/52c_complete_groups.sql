SELECT COUNT(*) AS unsupported_internal_pairs
FROM os_merges a JOIN os_merges b ON a.target=b.target AND a.source<b.source
LEFT JOIN os_merge_scores s ON s.a=a.source AND s.b=b.source
WHERE s.a IS NULL OR s.decision NOT IN ('common_effective_orcid','recurring_affiliation_and_related_topics',
                                       'recurring_distinctive_collaborators_and_related_topics')
