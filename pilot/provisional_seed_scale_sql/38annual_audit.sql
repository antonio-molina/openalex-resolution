SELECT y,COUNT(*) AS promoted,COUNTIF(d.moved_from_fragment) AS moved_excluding_survivor
FROM scale_delta d JOIN `__SCOPE__` s USING(w,ts)
GROUP BY y ORDER BY y DESC
