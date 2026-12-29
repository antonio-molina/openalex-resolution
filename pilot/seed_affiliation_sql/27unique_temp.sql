CREATE TEMP TABLE p2_unique AS
SELECT h.*,i.doi
FROM p2_hits h JOIN p2_inventory i USING(w,k)
QUALIFY COUNT(*) OVER (PARTITION BY h.w,h.k)=1
