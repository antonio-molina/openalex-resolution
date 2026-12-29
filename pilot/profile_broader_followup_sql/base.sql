CREATE TEMP TABLE ar_base AS
SELECT w,k,ts,profile_ref AS ref,state,account,block,paper FROM __PREVIOUS_FINAL__
