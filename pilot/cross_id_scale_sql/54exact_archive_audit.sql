SELECT COUNT(*) AS row_count,
 CAST(BIT_XOR(CAST(CONCAT('0x',SUBSTR(TO_HEX(SHA256(payload)),1,15)) AS INT64)) AS STRING) AS fingerprint,
 SUM(BYTE_LENGTH(payload)) AS payload_bytes
FROM xid_exact_archive
