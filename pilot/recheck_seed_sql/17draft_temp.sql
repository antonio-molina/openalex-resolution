CREATE TEMP TABLE seed_recheck_draft AS
SELECT w,k,ts,seed,y,previous_profile_ref,profile_ref AS reviewed_profile_ref,final_ref AS profile_ref,
       witness,target_name,peer_name,name_operation,affiliation_offset,affiliation_key,explanation
FROM seed_recheck_decisions WHERE decision='approved_draft'
