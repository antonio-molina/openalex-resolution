SELECT t.w,t.k,t.ts,t.cohort,t.y,c.ref AS source_ref, IFNULL(r.refs,0) AS name_frame_refs,
 CASE WHEN r.refs>192 THEN 'name_frame_bound'
      WHEN EXISTS(SELECT 1 FROM UNNEST(r.candidates) p JOIN xhist_candidate_sizes g ON g.ref=p WHERE g.bylines>180)
          THEN 'profile_history_bound'
      ELSE 'score' END AS gate,
 r.candidates
FROM xhist_target_tokens t JOIN xhist_corpus c USING(w,k,ts) LEFT JOIN xhist_candidate_refs r USING(w,k)
ORDER BY t.cohort,t.w,t.k
