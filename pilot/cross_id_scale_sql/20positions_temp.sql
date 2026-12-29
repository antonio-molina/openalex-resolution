CREATE TEMP TABLE xid_positions
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 16, 1)) AS
SELECT MOD(c.w,16) AS shard,c.w,c.k,c.ref,c.state,c.block,c.account,c.explicit_hold,
 c.state='provisional' AND c.account IS NULL AND NOT COALESCE(c.explicit_hold,FALSE) AS pending,
 IFNULL(a.institutions,[]) AS institutions,
 ARRAY(SELECT DISTINCT TRIM(REGEXP_REPLACE(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(p.block,NFKD),
     r'\p{M}',''),r'[^\p{L}\p{Nl}\p{No}]+',' '))
   FROM UNNEST(t.members) p WHERE p.k!=c.k AND p.frequency BETWEEN 1 AND 64 AND p.block IS NOT NULL) AS coauthors
FROM `__CORPUS__` c LEFT JOIN xid_affiliation_hashes a ON a.shard=MOD(c.w,16) AND a.w=c.w AND a.k=c.k
LEFT JOIN `__TEAMS__` t ON t.w=c.w
