CREATE TEMP TABLE established_delta AS
SELECT c.* FROM established_candidates c LEFT JOIN established_rejections r USING(w,k) WHERE r.w IS NULL
