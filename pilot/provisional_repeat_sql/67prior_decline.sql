SELECT COUNT(*) AS positions,COUNTIF(profile_state='provisional') AS still_provisional
FROM draft_index WHERE w=4210583209 AND k=1
