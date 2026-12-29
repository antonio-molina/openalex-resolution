WITH choices AS (
 SELECT c.target,c.rule,c.constraint_result,c.score,c.witnesses,COALESCE(m.target,c.target) AS survivor
 FROM os_checked c LEFT JOIN os_merges m ON m.source=c.target
 WHERE c.w=4210511356 AND c.k=5
), pairs AS (
 SELECT p.a,p.b,p.decision,p.recurring_aff,p.recurring_team,
        COALESCE(a.target,p.a)=COALESCE(b.target,p.b) AS same_survivor
 FROM os_merge_scores p JOIN choices l ON l.target=p.a JOIN choices r ON r.target=p.b
 LEFT JOIN os_merges a ON a.source=p.a LEFT JOIN os_merges b ON b.source=p.b
)
SELECT TO_JSON_STRING(STRUCT(
 ARRAY(SELECT AS STRUCT * FROM choices ORDER BY target) AS candidates,
 ARRAY(SELECT AS STRUCT * FROM pairs ORDER BY a,b) AS evaluated_pairs)) AS payload
