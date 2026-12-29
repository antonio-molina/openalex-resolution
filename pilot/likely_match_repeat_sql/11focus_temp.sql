CREATE TEMP TABLE lm_focus AS
SELECT ref FROM `__PREVIOUS_DECISIONS__`
WHERE outcome='competing_route_or_unavailable_root'
