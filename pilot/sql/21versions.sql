SELECT id,ts,latest,pub,kind,doi,venue,src,flag,topic,n,eligible,
 IF(n<=100,authors,NULL) earlier_byline
FROM history JOIN byline USING(id,ts)
WHERE ts!=latest AND id IN (SELECT id FROM focus)
ORDER BY id,ts
