WITH checked AS (
 SELECT p.*,
 IF(REGEXP_CONTAINS(compact,r'^[0-9]{15}[0-9X]$'),
   (SELECT MOD(12-MOD(SUM(CAST(SUBSTR(compact,i+1,1) AS INT64)*CAST(POW(2,15-i) AS INT64)),11),11)
    FROM UNNEST(GENERATE_ARRAY(0,14)) i),NULL) AS digit
 FROM profile_counts p
)
SELECT COUNT(*) AS profiles,SUM(authorships) AS authorships,
 (SELECT COUNT(*) FROM group_members) AS released_group_memberships,
 (SELECT COUNT(*) FROM profile_review) AS exported_profiles,
 COUNTIF(ref IS DISTINCT FROM
 UPPER(TO_HEX(SHA256(TO_JSON_STRING(STRUCT('orcid-name-v2' AS policy,compact AS compact,full_name AS block)))))
 OR orcids!=1 OR normalized_names!=1 OR missing!=0 OR digit IS NULL
 OR SUBSTR(compact,16,1)!=IF(digit=10,'X',CAST(digit AS STRING))
 OR works!=authorships OR works<2 OR origins!=1
 OR (matched_to_2025>0 AND origin_slice_end IS DISTINCT FROM 2025)
 OR (matched_to_2026>0 AND origin_slice_end IS DISTINCT FROM 2026)
 OR (SELECT SUM(y.works) FROM UNNEST(by_year) y)!=works
 OR (SELECT SUM(y.authorships) FROM UNNEST(by_year) y)!=authorships) AS errors
FROM checked
