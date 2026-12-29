CREATE TEMP TABLE eq_saturated AS
SELECT DISTINCT c.previous_ref
 FROM eq_unique c JOIN `__POSITIONS__` p ON p.ref=c.previous_ref
 JOIN eq_posts k ON k.block=p.block AND k.refs>128 AND
  (k.family='history' OR (k.family='seed' AND k.seed=p.seed))
 AND IF(k.kind='affiliation',k.signal IN UNNEST(p.institutions),k.signal IN UNNEST(p.coauthors))
 WHERE c.family!='orcid'
