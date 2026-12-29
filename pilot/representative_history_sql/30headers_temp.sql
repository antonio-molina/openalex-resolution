CREATE TEMP TABLE sampled_headers AS
SELECT n.w,r.id,r.doi,r.display_name AS title,r.publication_date AS pub,
 r.primary_location.source.id AS venue,r.primary_topic.id AS topic
FROM (SELECT DISTINCT w,ts FROM rule_needed) n
JOIN `singular-ally-404614.openalex_sept26.works_raw` r
 ON r.id=CONCAT('https://openalex.org/W',CAST(n.w AS STRING)) AND r.updated_date=n.ts
