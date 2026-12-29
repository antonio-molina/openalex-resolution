import json
from html import unescape
import re
import shutil
import subprocess
from unicodedata import category, normalize
import unittest

from pilot.cross_id_context_extract import unescape_udf, udf
from pilot.missing_orcid_history import institutions


@unittest.skipUnless(shutil.which('node'), 'Node is required for JavaScript parity checks')
class ContextualAffiliationTest(unittest.TestCase):
    def test_prefilter_keys_match_scorer_for_unicode_and_encoded_affiliations(self):
        cases = [
            ['School of Physics, Universit&eacute; de Montr&eacute;al'],
            ['Facultad de Ingeniería, Universidad Loyola Andaluc&iacute;a'],
            ['Faculty of Medicine, University of Pennsylvania Philadelphia PA USA [email redacted]'],
            ['Institute of Research, University of Oxford &amp; Hospital of St. John'],
            ['School of Natural Sciences, École Polytechnique Fédérale de Lausanne'],
            ['Science and Technology'],
        ]

        def body(sql):
            return sql.partition("r'''\n")[2][:-3]

        unescape_source, key_source = unescape_udf(), udf()
        self.assertLess(len(unescape_source.encode()), 32768)
        self.assertLess(len(key_source.encode()), 32768)
        program = ('const fs = require("node:fs");'
                   'const decode = affiliations => {' + body(unescape_source) + '};'
                   'const keys = affiliations => {' + body(key_source) + '};'
                   'const input = JSON.parse(fs.readFileSync(0, "utf8"));'
                   'console.log(JSON.stringify([input.cases.map(decode), input.normalized.map(keys)]));')
        normalized = [[dict(raw=normalize('NFKC', unescape(text).replace('[email redacted]', '')).casefold(),
                            components=[''.join(ch for ch in normalize('NFD', normalize('NFKC', part).casefold())
                                                if category(ch)[0] != 'M')
                                        for part in re.split(r'[,;\n]', unescape(text))])
                       for text in row] for row in cases]
        output = subprocess.check_output(['node', '-e', program],
                                         input=json.dumps(dict(cases=cases, normalized=normalized)), text=True)
        decoded, actual = json.loads(output)
        self.assertEqual([[unescape(text) for text in row] for row in cases], decoded)
        self.assertEqual([sorted(institutions({'raw_affiliations': row})) for row in cases], actual)
