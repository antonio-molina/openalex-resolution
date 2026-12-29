CREATE TEMP TABLE ta_team_links AS
SELECT f.w,f.ts,a.w AS other_w,a.ts AS other_ts,COUNT(*) AS peer_pairs,
 ARRAY_AGG(STRUCT(f.a,f.b) ORDER BY f.a,f.b LIMIT 4) AS witnesses
FROM ta_focal_team f JOIN ta_team_posts a ON a.profile_ref=f.a
JOIN ta_team_posts b ON b.profile_ref=f.b AND (b.w,b.ts)=(a.w,a.ts)
WHERE f.w!=a.w
GROUP BY f.w,f.ts,a.w,a.ts
