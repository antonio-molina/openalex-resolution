SELECT profile_ref,reason_code FROM hold_review_decisions
WHERE NOT release_hold AND reason_code='hold_pending_indexed_doi_review' ORDER BY profile_ref
