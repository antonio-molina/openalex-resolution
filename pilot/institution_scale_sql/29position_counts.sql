WITH flags AS (
 SELECT work_num,author_offset,COUNTIF(proposal IS NOT NULL)>0 AS has_proposal,
 COUNTIF(reason IN ('H','T','D','C'))>0 AS has_hold,
 COUNTIF(reason IN ('U','M'))>0 AS has_unresolved
 FROM affiliation_decisions GROUP BY work_num,author_offset
)
SELECT COUNT(*) AS explicit_positions,COUNTIF(has_proposal) AS positions_with_proposals,
 COUNTIF(has_hold) AS positions_with_hold,COUNTIF(has_unresolved) AS positions_with_unresolved,
 COUNTIF(NOT has_proposal) AS explicit_without_proposal
FROM flags
