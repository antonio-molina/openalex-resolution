CREATE TEMP TABLE likely_focal AS
SELECT s.*,p.block,p.seed,IF(s.stratum='masked_control',NULL,p.account) AS account,
 p.institutions,p.coauthors,p.paper,p.doi
FROM likely_sample s JOIN `__POSITIONS__` p USING(w,k,ts,ref)
