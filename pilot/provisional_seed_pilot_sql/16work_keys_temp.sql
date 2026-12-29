CREATE TEMP TABLE sampled_works AS
SELECT s.*
FROM (SELECT DISTINCT w,ts FROM sampled_positions) p
JOIN `__SCOPE__` s USING(w,ts)
