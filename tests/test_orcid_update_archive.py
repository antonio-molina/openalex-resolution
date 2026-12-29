import sqlite3
import unittest

from pilot.orcid_update_archive import FINAL_QUERY


class OrcidUpdateArchiveTests(unittest.TestCase):
    def test_final_explanation_uses_current_reference_and_name_evidence(self):
        with sqlite3.connect(':memory:') as db:
            db.execute('CREATE TABLE profiles (profile_ref BLOB,canonical_name TEXT,orcid TEXT)')
            db.execute('''CREATE TABLE assignments (
                work_num INTEGER,source_updated_at TEXT,author_offset INTEGER,publication_year INTEGER,
                doi TEXT,raw_name TEXT,previous_profile_ref BLOB,profile_ref BLOB,
                reason_code TEXT,name_operation TEXT
            )''')
            db.execute('INSERT INTO profiles VALUES (?,?,?)',
                       (bytes(32),'Amira Noor Rahman','0000000218250097'))
            db.execute('INSERT INTO assignments VALUES (?,?,?,?,?,?,?,?,?,?)',
                       (1,'2026-09-01 00:00:00',0,2026,'10.1/example','Amira N. Rahman',bytes([1])*32,
                        bytes(32),'new_orcid_compatible_name','initials_or_omitted_tokens'))
            db.execute('CREATE VIEW final_assignments AS '+FINAL_QUERY)
            cursor = db.execute('SELECT * FROM final_assignments')
            row = dict(zip([d[0] for d in cursor.description],cursor.fetchone(),strict=True))
            self.assertEqual(row['profile_ref'],'00'*32)
            self.assertNotIn('previous_profile_ref',row)
            self.assertIn('Amira N. Rahman',row['explanation'])
            self.assertIn('Amira Noor Rahman',row['explanation'])
            self.assertIn('0000-0002-1825-0097',row['explanation'])
            self.assertIn('initials',row['explanation'])
