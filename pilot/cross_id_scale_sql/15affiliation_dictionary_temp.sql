CREATE TEMP TABLE xid_affiliation_dictionary AS
SELECT raw, __AFFILIATION_KEYS__ AS keys FROM xid_affiliation_strings
