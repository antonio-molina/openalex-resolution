CREATE TEMP TABLE ct_route_transport AS
SELECT r.*,TO_JSON_STRING(e.attachments) AS attachment_proof,TO_JSON_STRING(e.rival_merges) AS rival_proof
FROM ct_final_routes r JOIN ct_route_evidence e USING(source,target,focal,rule)
