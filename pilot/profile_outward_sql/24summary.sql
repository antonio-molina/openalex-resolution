WITH focal AS (
 SELECT DISTINCT q.w,q.k,q.ts,q.account FROM po_postings q
 JOIN po_anchor_keys a USING(kind,token,signal)
 WHERE q.state='provisional' AND q.w!=a.w AND q.paper!=a.paper AND q.ref!=a.ref
), comparator AS (
 SELECT DISTINCT q.w,q.k,q.ts,q.ref AS control_target,a.ref AS reached_target FROM po_postings q
 JOIN po_anchor_keys a USING(kind,token,signal)
 WHERE q.previous_state='provisional' AND q.state='grouped' AND q.w!=a.w AND q.paper!=a.paper
), anchor_census AS (
 SELECT p.ref,COUNT(*) AS positions FROM po_anchor_features p GROUP BY p.ref
)
SELECT (SELECT COUNT(*) FROM po_anchors) AS anchors,
 (SELECT SUM(n) FROM po_anchors) AS published_history_bylines,
 (SELECT COUNT(*) FROM po_anchor_features) AS retrieved_history_bylines,
 (SELECT COUNTIF(c.positions!=a.n OR c.positions IS NULL) FROM po_anchors a LEFT JOIN anchor_census c USING(ref))
  AS incomplete_anchor_histories,
 (SELECT COUNT(*) FROM focal) AS provisional_retrieved,
 (SELECT COUNTIF(account IS NULL) FROM focal) AS provisional_retrieved_no_orcid,
 (SELECT COUNT(*) FROM po_joint) AS compared,
 (SELECT COUNTIF(outcome='newly_established') FROM po_joint) AS proposed,
 (SELECT COUNT(DISTINCT source) FROM po_joint WHERE outcome='newly_established') AS proposed_source_profiles,
 (SELECT COUNT(DISTINCT best.target) FROM po_joint WHERE outcome='newly_established') AS receiving_profiles,
 (SELECT COUNT(DISTINCT TO_JSON_STRING(STRUCT(w,k,ts))) FROM comparator) AS retrieved_already_established_by_control,
 (SELECT COUNT(DISTINCT IF(control_target=reached_target,TO_JSON_STRING(STRUCT(w,k,ts)),NULL)) FROM comparator)
  AS retrieved_already_established_by_control_to_sampled_anchor,
 (SELECT COUNTIF(outcome='newly_established' AND (best.outcome!='eligible' OR ARRAY_LENGTH(best.witnesses)=0
  OR best.target=source)) FROM po_joint) AS invalid
