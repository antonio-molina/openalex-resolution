CREATE TEMP TABLE corrected_hold_recheck AS
SELECT h.*,0 AS remaining_repeated,FALSE AS clear_hold FROM `__BASE__.hold_release_overlay` h WHERE h.held_bylines<0
