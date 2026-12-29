SELECT previous_ref,total_bylines,retained_bylines,partitions,children
FROM split_delta ORDER BY total_bylines DESC,previous_ref LIMIT 100
