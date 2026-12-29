SELECT COUNTIF(d.proposal IS NOT NULL AND (s.group_held OR s.position_held OR s.sensitive)) AS violations,
 COUNTIF(s.group_held) AS held_group_claims,COUNTIF(s.position_held) AS held_position_claims,
 COUNTIF(s.sensitive) AS sensitive_work_claims,
 COUNTIF(s.code IS NULL OR s.code='') AS missing_source_codes
FROM affiliation_decisions d JOIN position_state s USING(work_num,author_offset)
