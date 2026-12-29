SELECT COUNT(*) AS positions,
 BIT_XOR(FARM_FINGERPRINT(CONCAT(CAST(w AS STRING),'/',CAST(k AS STRING),'/',CAST(ts AS STRING),
                            '/',TO_HEX(previous_ref),'/',TO_HEX(profile_ref)))) AS assignments_xor,
 (SELECT BIT_XOR(FARM_FINGERPRINT(CONCAT(TO_HEX(old_ref),'/',TO_HEX(profile_ref),'/',
      CAST(lw AS STRING),'/',CAST(lk AS STRING),'/',CAST(rw AS STRING),'/',CAST(rk AS STRING),
      '/',aff,'/',team,'/',op))) FROM scale_routes) AS routes_xor,
 (SELECT BIT_XOR(FARM_FINGERPRINT(CONCAT(previous_ref,'/',previous_target,'/',profile_ref)))
  FROM scale_alias_updates) AS aliases_xor
FROM scale_delta
