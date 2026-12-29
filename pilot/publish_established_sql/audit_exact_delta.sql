WITH checked AS (
 SELECT d.work_id,d.source_updated_at,d.author_offset,COUNTIF(a.work_id IS NOT NULL) AS matches,
        COUNTIF(a.profile_ref=d.profile_ref AND a.profile_state='grouped'
            AND a.reason_code=d.reason_code AND a.explanation=JSON_VALUE(d.evidence_json,'$.explanation')) AS expected
 FROM `__DEST__.assignment_delta` d
 LEFT JOIN `__DEST__.authorship_assignments` a USING(work_id,source_updated_at,author_offset)
 GROUP BY d.work_id,d.source_updated_at,d.author_offset
), base_counts AS (
 SELECT r.old_ref,COUNT(*) AS n,COUNTIF(a.profile_state!='grouped') AS held
 FROM `__BASE__.authorship_assignments` a JOIN `__DEST__.merge_redirects` r ON a.profile_ref=r.old_ref
 GROUP BY r.old_ref
), new_counts AS (
 SELECT previous_ref,COUNT(*) AS n FROM `__DEST__.assignment_delta` GROUP BY previous_ref
)
SELECT (SELECT COUNT(*) FROM checked) AS bylines,
       (SELECT COUNTIF(matches!=1 OR expected!=1) FROM checked) AS assignment_errors,
       (SELECT COUNT(*) FROM base_counts b FULL OUTER JOIN new_counts d ON b.old_ref=d.previous_ref
        WHERE b.n IS DISTINCT FROM d.n OR b.held!=0) AS incomplete_or_held_retirees,
       (SELECT COUNT(*) FROM `__DEST__.assignment_delta` d
        JOIN `__BASE__.multiple_orcid_holds` h USING(work_id,source_updated_at,author_offset)) AS held_positions
