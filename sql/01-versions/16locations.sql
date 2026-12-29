WITH per_id AS (
 SELECT id,COUNT(*) copies,LOGICAL_OR(repo) any_repo,LOGICAL_OR(journal) any_journal,
 COUNTIF(repo AND journal) together,COUNTIF(src='repository') primary_repos,
 COUNTIF(src='journal') primary_journals
 FROM versions GROUP BY id
)
SELECT copies,any_repo,any_journal,together,primary_repos,primary_journals,COUNT(*) ids
FROM per_id GROUP BY ALL ORDER BY ids DESC
