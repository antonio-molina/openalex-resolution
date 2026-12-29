SELECT s.outcome,s.source,s.target,
 q.status,q.shared_collaborators,q.supporting_papers,q.witnesses,r.attachments,r.rival_merges
FROM ct_review_cases s LEFT JOIN ct_ranked q ON s.source=q.source AND s.target=q.target
LEFT JOIN ct_route_evidence r ON s.outcome='proposed' AND s.source=r.source
