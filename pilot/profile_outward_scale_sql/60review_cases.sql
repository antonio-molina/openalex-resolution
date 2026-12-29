SELECT TO_JSON_STRING(c) AS payload FROM os_review_cases c
ORDER BY panel,kind,pos,outcome,incoming.w,incoming.k
