# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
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

            result = generic_enclosures(root, 'GENERIC')
            self.assertEqual(len(result), 1)
            enclosure = result[0]
            self.assertEqual(enclosure['model'], 'GENERIC')
            self.assertEqual(enclosure['front_slots'], 2)
            self.assertEqual(enclosure['id'], generic_enclosures(root, 'GENERIC')[0]['id'])
            self.assertEqual(enclosure['elements']['Array Device Slot'][1]['dev'], 'sda')
            self.assertIsNone(enclosure['elements']['Array Device Slot'][2]['dev'])
            self.assertEqual(enclosure['elements']['Array Device Slot'][2]['status'], 'Not installed')
            self.assertEqual(enclosure['status'], ['OK'])
            self.assertTrue(enclosure['elements']['Array Device Slot'][1]['supports_identify_light'])
            set_generic_slot_light(enclosure['id'], 1, 'ON', root, 'GENERIC')
            self.assertEqual((bay_one / 'locate').read_text(), '1')
            set_generic_slot_light(enclosure['id'], 1, 'CLEAR', root, 'GENERIC')
            self.assertEqual((bay_one / 'locate').read_text(), '0')
            with self.assertRaises(ValueError):
                set_generic_slot_light(enclosure['id'], 2, 'ON', root, 'GENERIC')
            with self.assertRaises(ValueError):
                set_generic_slot_light(enclosure['id'], 1, 'INVALID', root, 'GENERIC')
            with self.assertRaises(ValueError):
                set_generic_slot_light('../etc', 1, 'ON', root, 'GENERIC')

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


    def test_mini_r_preserves_zero_slot_and_excludes_non_bays(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'enclosure'
            first = root / '8:0:0:0' / 'Slot 00'
            phantom = root / '16:0:0:0' / 'Slot 00'
            (first / 'device' / 'block' / 'sda').mkdir(parents=True)
            phantom.mkdir(parents=True)
            (first / 'slot').write_text('0\n')
            (first / 'status').write_text('OK\n')
            (first / 'locate').write_text('0\n')
            (phantom / 'slot').write_text('0\n')
            (phantom / 'status').write_text('unknown\n')
            (phantom / 'locate').write_text('0\n')

            result = generic_enclosures(root, 'TRUENAS-MINI-R')
            self.assertEqual(len(result), 1)
            bay = result[0]['elements']['Array Device Slot'][0]
            self.assertEqual(bay['dev'], 'sda')
            self.assertFalse(bay['supports_identify_light'])
            with self.assertRaises(ValueError):
                set_generic_slot_light(result[0]['id'], 0, 'ON', root, 'TRUENAS-MINI-R')

            generic = generic_enclosures(root, 'GENERIC')
            self.assertEqual(sum(item['front_slots'] for item in generic), 2)
            physical = next(item for item in generic if item['elements']['Array Device Slot'][0]['dev'] == 'sda')
            set_generic_slot_light(physical['id'], 0, 'ON', root, 'GENERIC')
            self.assertEqual((first / 'locate').read_text(), '1')
            self.assertEqual((phantom / 'locate').read_text(), '0\n')


    def test_mini_r_live_shape_twelve_bays_across_sysfs_links(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / 'class' / 'enclosure'
            root.mkdir(parents=True)
            for name, count in (('8:0:0:0', 8), ('16:0:0:0', 7)):
                target = base / 'devices' / name
                target.mkdir(parents=True)
                (root / name).symlink_to(target, target_is_directory=True)
                for slot in range(count):
                    bay = target / f'Slot {slot:02d}'
                    bay.mkdir()
                    (bay / 'slot').write_text(str(slot))
                    phantom = name == '16:0:0:0' and slot < 3
                    dev = {('8:0:0:0', 0): 'sda', ('8:0:0:0', 1): 'sdb',
                           ('8:0:0:0', 2): 'sdc', ('16:0:0:0', 4): 'sdd',
                           ('16:0:0:0', 5): 'sde', ('16:0:0:0', 6): 'sdf'}.get((name, slot))
                    if dev:
                        (bay / 'device' / 'block' / dev).mkdir(parents=True)
                    (bay / 'status').write_text('unknown' if phantom else 'OK' if dev else 'not installed')
                    (bay / 'locate').write_text('0')
            result = generic_enclosures(root, 'TRUENAS-MINI-R')
            self.assertEqual(len(result), 1)
            enclosure = result[0]
            self.assertEqual(enclosure['id'], '3000000000000001')
            self.assertEqual(enclosure['model'], 'MINI-R')
            self.assertEqual(enclosure['front_slots'], 12)
            slots = enclosure['elements']['Array Device Slot']
            self.assertEqual(set(slots), set(range(1, 13)))
            self.assertEqual([slots[n]['original']['slot'] for n in range(1, 13)],
                             list(range(8)) + list(range(3, 7)))
            self.assertEqual([slots[n]['original']['enclosure_id'] for n in range(1, 13)],
                             [helper['_enclosure_id']('8:0:0:0')] * 8 +
                             [helper['_enclosure_id']('16:0:0:0')] * 4)
            self.assertEqual([slots[n]['dev'] for n in range(1, 13)],
                             ['sda', 'sdb', 'sdc', None, None, None, None, None,
                              None, 'sdd', 'sde', 'sdf'])
            self.assertTrue(all(not slot['supports_identify_light'] for slot in slots.values()))


    def test_mini_r_shifted_scsi_ids_keep_twelve_bays(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'enclosure'
            for name, count in (('9:0:0:0', 8), ('17:0:0:0', 7)):
                device = root / name / 'device'
                device.mkdir(parents=True)
                (device / 'vendor').write_text('AHCI\n')
                (device / 'model').write_text('SGPIO Enclosure\n')
                for number in range(count):
                    bay = root / name / f'Slot {number:02d}'
                    bay.mkdir()
                    (bay / 'slot').write_text(str(number))
                    (bay / 'status').write_text('unknown' if name.startswith('17:') and number < 3 else 'not installed')
            result = generic_enclosures(root, 'TRUENAS-MINI-R')
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]['id'], '3000000000000001')
            self.assertEqual(result[0]['front_slots'], 12)
            self.assertFalse(any(bay['supports_identify_light'] for bay in
                                 result[0]['elements']['Array Device Slot'].values()))

    def test_mini_r_external_enclosure_keeps_its_bays_and_light(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'enclosure'
            for name, count in (('8:0:0:0', 8), ('16:0:0:0', 4)):
                for number in range(count):
                    bay = root / name / f'Slot {number:02d}'
                    bay.mkdir(parents=True)
                    (bay / 'slot').write_text(str(number))
                    (bay / 'status').write_text('not installed')
                    (bay / 'locate').write_text('0')
            external = root / '4:0:0:0' / 'Slot 00'
            external.mkdir(parents=True)
            (external / 'slot').write_text('1')
            (external / 'status').write_text('unknown')
            (external / 'locate').write_text('0')
            result = generic_enclosures(root, 'TRUENAS-MINI-R')
            self.assertEqual(len(result), 2)
            self.assertEqual(result[0]['id'], '3000000000000001')
            self.assertEqual(result[0]['front_slots'], 12)
            extra = result[1]
            self.assertEqual(extra['name'], '4:0:0:0')
            self.assertTrue(extra['elements']['Array Device Slot'][1]['supports_identify_light'])
            set_generic_slot_light(extra['id'], 1, 'ON', root, 'TRUENAS-MINI-R')
            self.assertEqual((external / 'locate').read_text(), '1')


if __name__ == '__main__':
    unittest.main()
