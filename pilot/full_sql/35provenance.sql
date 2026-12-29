WITH fingerprint AS (
 SELECT status,COUNT(*) n,
 BIT_XOR(FARM_FINGERPRINT(TO_JSON_STRING(STRUCT(id,ts,k,proposal)))) membership_fingerprint
 FROM assignments GROUP BY status
)
SELECT * FROM fingerprint ORDER BY status
