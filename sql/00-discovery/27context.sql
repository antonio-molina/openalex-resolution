WITH chosen AS (
 SELECT normalized_name FROM name_block_stats_2026
 WHERE authorships BETWEEN 8 AND 20 AND openalex_profiles>1
 ORDER BY FARM_FINGERPRINT(normalized_name) LIMIT 10
), focal AS (
 SELECT a.normalized_name,work_id,author_index,openalex_author_id,topic,source_id,institution_ids
 FROM authorships_2026 a JOIN chosen USING(normalized_name)
), teams AS (
 SELECT work_id,COUNT(*) team_size,ARRAY_AGG(STRUCT(author_index,normalized_name) ORDER BY author_index LIMIT 30) members
 FROM authorships_2026 WHERE work_id IN (SELECT work_id FROM focal)
 GROUP BY work_id
)
SELECT f.normalized_name,f.work_id,f.author_index,f.openalex_author_id,f.topic,f.source_id,f.institution_ids,team_size,
 ARRAY(SELECT x.normalized_name FROM UNNEST(members) x WHERE x.author_index!=f.author_index AND x.normalized_name IS NOT NULL AND team_size<=30 ORDER BY x.author_index) collaborator_names
FROM focal f JOIN teams USING(work_id)
ORDER BY f.normalized_name,f.work_id,f.author_index
