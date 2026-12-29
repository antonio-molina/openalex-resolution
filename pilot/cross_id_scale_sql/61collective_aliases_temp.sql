CREATE TEMP TABLE xid_collective_aliases AS
SELECT DISTINCT ref FROM xid_positions
WHERE REGEXP_CONTAINS(block,r'\b(consortium|committee|collaboration|study group|investigators|task force|network|working group)\b')
