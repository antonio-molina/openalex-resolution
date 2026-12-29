SELECT COUNT(*) AS positions,COUNT(DISTINCT CONCAT(w,':',k,':',UNIX_MICROS(ts))) AS unique_positions
FROM lm_final
