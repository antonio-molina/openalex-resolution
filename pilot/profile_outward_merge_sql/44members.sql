SELECT TO_JSON_STRING(STRUCT(ref,profile_state,w,k,ts,paper,block,account,doi,year))
  AS payload FROM po_merge_history ORDER BY ref,w,k
