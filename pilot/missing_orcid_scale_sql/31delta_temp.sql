CREATE TEMP TABLE m_delta AS
WITH witnesses AS (
 SELECT w1 AS w,k1 AS k,w2 AS peer_w,k2 AS peer_k,collaborators,
        witness.i1 AS affiliation_offset,witness.i2 AS peer_affiliation_offset,witness.rule AS rule
 FROM m_edges
 UNION ALL
 SELECT w2,k2,w1,k1,collaborators,witness.i2,witness.i1,witness.rule FROM m_edges
), chosen AS (
 SELECT i.w,i.k,i.ts,i.y,i.profile_ref AS previous_profile_ref,c.profile_ref,c.signature,
        c.anchor_ref IS NOT NULL AS existing_group,i.block AS normalized_name,
        peer.w AS peer_w,peer.k AS peer_k,peer.ts AS peer_ts,support.rule,support.collaborators,
        support.affiliation_offset,support.peer_affiliation_offset,
        i.seed>0 AND i.seed=peer.seed AS openalex_candidate_hint
 FROM m_neighborhoods n JOIN m_clique_policy c USING(signature)
 JOIN m_inventory i ON i.w=n.w AND i.k=n.k
 JOIN witnesses support ON support.w=n.w AND support.k=n.k
 JOIN m_inventory peer ON peer.w=support.peer_w AND peer.k=support.peer_k
 JOIN m_neighborhoods pn ON pn.w=peer.w AND pn.k=peer.k AND pn.signature=c.signature
 WHERE c.decision='accepted' AND i.role='target' AND (c.anchor_ref IS NULL OR peer.profile_ref=c.anchor_ref)
 QUALIFY ROW_NUMBER() OVER (PARTITION BY i.w,i.k ORDER BY
   support.rule='exact_raw_affiliation_and_team' DESC,ARRAY_LENGTH(support.collaborators) DESC,peer.y DESC,peer.w,peer.k)=1
)
SELECT *,
       IF(existing_group,'attach_context_corroborated','cluster_context_corroborated') AS reason_code,
       CONCAT('The full author name agrees with a separate work ',
              CONCAT('https://openalex.org/W',CAST(peer_w AS STRING)),'. The bylines share ',
              IF(rule='exact_raw_affiliation_and_team','a normalized raw affiliation',
                 'a five-word phrase in their raw affiliations'),
              ' and ',CAST(ARRAY_LENGTH(collaborators) AS STRING),' distinctive collaborator names. ',
              IF(existing_group,'The corroborating work belongs to this profile.',
                 'The works in this new profile corroborate one another under the same checks.')) AS explanation
FROM chosen
