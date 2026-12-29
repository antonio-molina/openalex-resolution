CREATE TEMP TABLE scale_scored AS
SELECT * FROM scale_score_0 UNION ALL SELECT * FROM scale_score_1
UNION ALL SELECT * FROM scale_score_2 UNION ALL SELECT * FROM scale_score_3
