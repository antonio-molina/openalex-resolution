CREATE TEMP TABLE eq_account_decisions AS
SELECT account,PARSE_JSON(eq_account_cluster(payload)) AS decision FROM eq_account_payload
