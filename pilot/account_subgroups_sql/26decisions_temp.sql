CREATE TEMP TABLE indexed_decisions AS
SELECT account,PARSE_JSON(decisions) AS decision FROM (
__SCORE_UNION__
)
