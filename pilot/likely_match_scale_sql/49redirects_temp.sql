CREATE TEMP TABLE lm_redirects AS
SELECT r.source AS previous_ref,r.target AS profile_ref,r.rule
FROM lm_routes r JOIN lm_initial i ON i.ref=r.source
