CREATE TEMP TABLE ta_histories_full AS
WITH refs AS (SELECT source AS profile_ref FROM ta_selected_full UNION DISTINCT SELECT target FROM ta_selected_full)
SELECT p.profile_ref,p.w,p.ts,p.k,p.paper,p.account,p.block,p.state,p.held,h.published
FROM `__FINAL__` p JOIN refs USING(profile_ref) JOIN `__WORKS__` h USING(w,ts)
