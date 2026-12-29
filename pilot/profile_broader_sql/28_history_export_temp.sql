CREATE TEMP TABLE bp_history_export AS
SELECT * EXCEPT(ts),UNIX_MICROS(ts) AS source_updated_at_us FROM bp_history
