SELECT COUNT(*) AS authorships,COUNTIF(missing_affiliation_evidence) AS missing,
 COUNTIF(proposed_affiliations>0) AS positions_with_proposals,
 COUNTIF(proposed_affiliations>0 AND profile_state IN ('held','grouped_on_hold')) AS hold_errors,
 SUM(explicit_affiliation_claims) AS explicit_claims,SUM(proposed_affiliations) AS proposals,
 SUM(held_affiliations) AS held_claims,SUM(unresolved_affiliations) AS unresolved_claims
FROM `singular-ally-404614.openalex_resolution_sept26_institutions_2014_2026_v1.authorship_review`
