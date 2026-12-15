# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
"""Legacy train parsing must preserve the release major."""

import ast
from pathlib import Path
import unittest


SOURCE = Path(__file__).resolve().parents[4] / 'plugins/update.py'
NODE = next(node for node in ast.parse(SOURCE.read_text()).body
            if isinstance(node, ast.FunctionDef) and node.name == 'parse_train_name')


class TrainNameTests(unittest.TestCase):
    def test_legacy_and_current_forms(self):
        namespace = {}
        exec(compile(ast.Module(body=[NODE], type_ignores=[]), str(SOURCE), 'exec'), namespace)
        parse = namespace['parse_train_name']
        self.assertEqual(parse('TrueNAS-SCALE-Angelfish'), ['Angelfish', ''])
        self.assertEqual(parse('TrueNAS-SCALE-25.04-STABLE'), ['25.04', 'STABLE'])
        self.assertEqual(parse('TrueNAS-25.04-STABLE'), ['25.04', 'STABLE'])
        self.assertEqual(parse('geNASis-26.2-STABLE'), ['26.2', 'STABLE'])


if __name__ == '__main__':
    unittest.main()
