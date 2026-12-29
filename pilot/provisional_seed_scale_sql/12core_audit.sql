SELECT COUNT(*) AS positions,COUNT(DISTINCT seed) AS seeds,COUNTIF(held) AS held,
       COUNTIF(ref IS NULL OR BYTE_LENGTH(ref)!=32 OR profile_size<1) AS invalid
FROM scale_core
