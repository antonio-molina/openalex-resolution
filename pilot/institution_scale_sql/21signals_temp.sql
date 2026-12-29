CREATE TEMP TABLE affiliation_signals AS
SELECT DISTINCT c.normalized
FROM affiliation_claims c JOIN position_state s USING(work_num,author_offset)
WHERE c.normalized!='' AND NOT (s.group_held OR s.position_held OR s.sensitive)
