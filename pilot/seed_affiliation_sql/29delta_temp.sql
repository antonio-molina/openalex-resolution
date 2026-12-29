CREATE TEMP TABLE p2_delta AS
SELECT d.*,'attach_seed_name_raw_affiliation' AS reason_code,
       CONCAT('The OpenAlex author ID points to this profile. The byline name ',
          CASE d.name_operation WHEN 'normalized_full_name' THEN 'matches after normalization'
             WHEN 'equivalent_name_tokens' THEN 'has equivalent name tokens'
             ELSE 'agrees after matching initials or allowing omitted name parts' END,
          ' on work https://openalex.org/W',CAST(d.witness.w AS STRING),
          ', and those same two bylines report the same normalized raw affiliation.') AS explanation
FROM p2_unique d LEFT JOIN p2_duplicate_guards g USING(w,k)
WHERE g.w IS NULL
