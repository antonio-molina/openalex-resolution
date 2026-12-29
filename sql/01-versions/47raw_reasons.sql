SELECT first_ok,last_ok,first_v.reason old_reason,last_v.reason new_reason,
 first_v.kind old_kind,last_v.kind new_kind,COUNT(*) ids,
 COUNTIF(first_v.src='journal' AND first_v.sid=last_v.sid) same_journal_id,
 COUNTIF(first_v.flag OR last_v.flag OR first_v.kind='retraction' OR last_v.kind='retraction') sensitive
FROM ordered_raw WHERE copies=2 AND (first_ok OR last_ok)
GROUP BY first_ok,last_ok,old_reason,new_reason,old_kind,new_kind ORDER BY ids DESC,old_kind,new_kind
