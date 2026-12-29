SELECT p.reason_code,COUNT(*) AS bylines,COUNT(DISTINCT TO_JSON_STRING(p.anchor)) AS profiles,
       COUNTIF(p.w=p.anchor.w AND p.k=p.anchor.k) AS self_anchors,
       COUNTIF(i.w IS NULL OR i.profile_ref IS NOT NULL OR d.w IS NOT NULL OR a.w IS NULL) AS invalid
FROM provisional_delta p LEFT JOIN inventory i USING(w,k,ts)
LEFT JOIN established_delta d USING(w,k)
LEFT JOIN provisional_delta a ON p.anchor.w=a.w AND p.anchor.k=a.k AND p.anchor.ts=a.ts
GROUP BY p.reason_code ORDER BY reason_code
