CREATE TEMP TABLE focus AS
SELECT u.*,c.stratum
FROM universe u JOIN chosen_blocks c USING(block)
