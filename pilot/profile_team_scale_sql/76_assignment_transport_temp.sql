CREATE TEMP TABLE ct_assignment_transport AS
SELECT w,k,UNIX_MICROS(ts) AS source_updated_at_us,d.* EXCEPT(w,k,ts)
FROM ct_assignment_delta d
