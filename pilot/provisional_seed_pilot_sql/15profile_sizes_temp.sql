CREATE TEMP TABLE profile_sizes AS
SELECT p.profile_ref,b.works AS profile_size
FROM (SELECT DISTINCT profile_ref FROM sampled_positions) p
JOIN `__BASE__.provisional_index` b USING(profile_ref)
