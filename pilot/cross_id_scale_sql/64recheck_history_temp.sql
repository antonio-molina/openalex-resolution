CREATE TEMP TABLE xid_recheck_history AS
SELECT h.ref,h.payload FROM xid_history h
JOIN (SELECT DISTINCT ref FROM (__RECHECK_UNION__)) r USING(ref)
