WITH coverage AS (
 SELECT id, COUNTIF(is_xpac) xpac_versions,COUNTIF(is_xpac IS NULL) missing_xpac
 FROM `singular-ally-404614.openalex_sept26.works_raw`
 WHERE id IN (SELECT id FROM raw_scope) GROUP BY id
)
SELECT copies,first_ok OR last_ok direct,xpac_versions,missing_xpac,COUNT(*) ids
FROM ordered_raw JOIN coverage USING(id) GROUP BY copies,direct,xpac_versions,missing_xpac ORDER BY ids DESC
