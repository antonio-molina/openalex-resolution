CREATE TEMP TABLE os_attachments AS
SELECT p.w,p.k,p.ts,p.source,p.best.survivor AS target,p.best.target AS witness_ref,
 p.best.rule,p.best.witnesses,p.best.score,
 CASE p.best.rule WHEN 'same_effective_orcid'
  THEN 'The byline has a compatible name and the same effective ORCID on a distinct work in the established profile.'
  WHEN 'openalex_id_with_context'
  THEN 'The compatible names share an OpenAlex author ID and published affiliation or distinctive coauthor evidence.'
  ELSE 'The compatible names are linked by affiliation or distinctive coauthor evidence on independent works in the established profile.'
 END || IF(p.best.survivor!=p.best.target,
      ' The supporting profile joined the surviving established profile after direct history checks.','') AS explanation
FROM os_preferred p JOIN os_attachment_targets t USING(source)
LEFT JOIN os_attachment_work_blocks w ON w.source=p.source AND w.target=t.target
LEFT JOIN os_joint_accounts a ON a.target=t.target
LEFT JOIN os_joint_names n ON n.target=t.target
LEFT JOIN os_attachment_separation s ON s.source=p.source AND s.target=t.target
WHERE p.outcome='eligible' AND t.targets=1 AND p.best.survivor=t.target
  AND w.source IS NULL AND a.target IS NULL AND n.target IS NULL AND s.source IS NULL
