CREATE TEMP TABLE xid_wanted AS
SELECT DISTINCT ref FROM (__SCOPE_UNION__),UNNEST(profile_refs) ref WHERE gate='score'
