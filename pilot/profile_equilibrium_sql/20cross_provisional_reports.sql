WITH proposed AS (
 SELECT TO_JSON_STRING(d) AS payload FROM eq_cross_draft d
 QUALIFY ROW_NUMBER() OVER(ORDER BY FARM_FINGERPRINT(provisional_survivor),provisional_survivor)<=100
), retained AS (
 SELECT TO_JSON_STRING(STRUCT(g.survivor,g.block,g.members,g.bylines,g.coauthor_a,g.coauthor_b,
 'The complete histories or publication keys failed the subgroup safety check.' AS explanation)) AS payload
 FROM eq_cross_groups g LEFT JOIN eq_cross_supported s USING(survivor)
 WHERE s.survivor IS NULL
 QUALIFY ROW_NUMBER() OVER(ORDER BY FARM_FINGERPRINT(g.survivor),g.survivor)<=100
)
SELECT 'new_subgroup' AS outcome,payload FROM proposed UNION ALL SELECT 'declined',payload FROM retained
