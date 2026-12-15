# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis

import runpy
import tempfile
import unittest
from pathlib import Path


HELPER = Path(__file__).resolve().parents[4] / 'utils' / 'enclosure_sysfs.py'
helper = runpy.run_path(str(HELPER))
generic_enclosures = helper['generic_enclosures']
set_generic_slot_light = helper['set_generic_slot_light']


class GenericEnclosureTests(unittest.TestCase):
    def test_generic_enclosure_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'enclosure'
            bay_one = root / '0:0:28:0' / 'Slot 00'
            bay_two = root / '0:0:28:0' / 'Slot 01'
            (bay_one / 'device' / 'block' / 'sda').mkdir(parents=True)
            bay_two.mkdir(parents=True)
            (bay_one / 'slot').write_text('1\n')
            (bay_one / 'status').write_text('OK\n')
            (bay_one / 'locate').write_text('0\n')
            (bay_two / 'slot').write_text('2\n')
            (bay_two / 'status').write_text('not installed\n')

            result = generic_enclosures(root)
            self.assertEqual(len(result), 1)
            enclosure = result[0]
            self.assertEqual(enclosure['model'], 'GENERIC')
            self.assertEqual(enclosure['front_slots'], 2)
            self.assertEqual(enclosure['id'], generic_enclosures(root)[0]['id'])
            self.assertEqual(enclosure['elements']['Array Device Slot'][1]['dev'], 'sda')
            self.assertIsNone(enclosure['elements']['Array Device Slot'][2]['dev'])
            self.assertEqual(enclosure['elements']['Array Device Slot'][2]['status'], 'Not installed')
            self.assertEqual(enclosure['status'], ['OK'])
            self.assertTrue(enclosure['elements']['Array Device Slot'][1]['supports_identify_light'])
            set_generic_slot_light(enclosure['id'], 1, 'ON', root)
            self.assertEqual((bay_one / 'locate').read_text(), '1')
            set_generic_slot_light(enclosure['id'], 1, 'CLEAR', root)
            self.assertEqual((bay_one / 'locate').read_text(), '0')
            with self.assertRaises(ValueError):
                set_generic_slot_light(enclosure['id'], 2, 'ON', root)
            with self.assertRaises(ValueError):
                set_generic_slot_light(enclosure['id'], 1, 'INVALID', root)
            with self.assertRaises(ValueError):
                set_generic_slot_light('../etc', 1, 'ON', root)

    def test_critical_bay_sets_enclosure_health(self):
        with tempfile.TemporaryDirectory() as directory:
            bay = Path(directory) / 'enclosure' / '0:0:28:0' / 'Slot 00'
            bay.mkdir(parents=True)
            (bay / 'slot').write_text('1')
            (bay / 'status').write_text('critical')
            result = generic_enclosures(Path(directory) / 'enclosure')
            self.assertEqual(result[0]['status'], ['CRIT'])
            self.assertEqual(result[0]['elements']['Array Device Slot'][1]['status'], 'Critical')

    def test_missing_enclosure_class(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(generic_enclosures(Path(directory) / 'missing'), [])


if __name__ == '__main__':
    unittest.main()
