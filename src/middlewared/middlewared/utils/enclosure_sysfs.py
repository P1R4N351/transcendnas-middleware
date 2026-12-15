# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
"""Generic Linux sysfs enclosure inventory."""

import hashlib
from pathlib import Path


SYSFS_ENCLOSURES = Path('/sys/class/enclosure')
SLOT_STATUS = {
    'OK': 'OK',
    'critical': 'Critical',
    'non-critical': 'Noncritical',
    'unrecoverable': 'Unrecoverable',
    'not installed': 'Not installed',
    'unknown': 'Unknown',
    'unavailable': 'Not available',
    'unsupported': 'Unsupported',
}
ENCLOSURE_STATUS = {
    'critical': 'CRIT',
    'non-critical': 'NON-CRIT',
    'unrecoverable': 'UNRECOV',
}


def _read_text(path, default=''):
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return default


def _slot_number(path, fallback):
    value = _read_text(path / 'slot')
    try:
        number = int(value)
    except ValueError:
        return fallback
    return number if number > 0 else fallback


def _block_device(path):
    block = path / 'device' / 'block'
    try:
        names = sorted(p.name for p in block.iterdir() if p.name)
    except OSError:
        return None
    return names[0] if names else None


def _enclosure_id(name):
    return 'sysfs-' + hashlib.sha256(name.encode()).hexdigest()[:16]


def generic_enclosures(root=SYSFS_ENCLOSURES):
    """Read only kernel-enumerated bays. A missing class means no SES inventory."""
    try:
        devices = sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.name)
    except OSError:
        return []

    enclosures = []
    for device in devices:
        slots = {}
        conditions = set()
        try:
            children = sorted((p for p in device.iterdir() if p.is_dir()), key=lambda p: p.name)
        except OSError:
            continue
        for fallback, child in enumerate(children, 1):
            if not (child / 'slot').exists() and not (child / 'device').exists():
                continue
            number = _slot_number(child, fallback)
            while number in slots:
                number += 1
            raw_status = _read_text(child / 'status', 'unknown')
            status = SLOT_STATUS.get(raw_status, 'Unknown')
            conditions.add(ENCLOSURE_STATUS.get(raw_status, 'OK'))
            dev = _block_device(child)
            locate = child / 'locate'
            light_value = _read_text(locate, '')
            slots[number] = {
                'descriptor': child.name,
                'status': status,
                'dev': dev,
                'supports_identify_light': light_value in ('0', '1'),
                'drive_bay_light_status': 'ON' if light_value == '1' else 'OFF' if light_value == '0' else None,
                'is_front': True,
                'is_top': False,
                'is_rear': False,
                'is_internal': False,
                'original': {
                    'enclosure_id': _enclosure_id(device.name),
                    'enclosure_sg': '',
                    'enclosure_bsg': '',
                    'descriptor': child.name,
                    'slot': number,
                },
                'value': None,
                'value_raw': 0,
            }
        if not slots:
            continue
        enclosure_id = _enclosure_id(device.name)
        enclosures.append({
            'name': device.name,
            'model': 'GENERIC',
            'controller': False,
            'dmi': '',
            'status': [next((value for value in ('UNRECOV', 'CRIT', 'NON-CRIT') if value in conditions), 'OK')],
            'id': enclosure_id,
            'vendor': '',
            'product': device.name,
            'revision': '',
            'bsg': '',
            'sg': '',
            'pci': '',
            'rackmount': False,
            'top_loaded': False,
            'front_loaded': True,
            'front_slots': len(slots),
            'rear_slots': 0,
            'top_slots': 0,
            'internal_slots': 0,
            'elements': {'Array Device Slot': slots},
            'label': '',
        })
    return enclosures


def set_generic_slot_light(enclosure_id, slot, status, root=SYSFS_ENCLOSURES):
    """Write a kernel-enumerated locate attribute and verify its readback."""
    if not isinstance(enclosure_id, str) or not isinstance(slot, int) or isinstance(slot, bool) or slot < 1:
        raise ValueError('Invalid enclosure or slot')
    if status not in ('ON', 'OFF', 'CLEAR'):
        raise ValueError('Invalid drive-bay light status')

    enclosure = next((item for item in generic_enclosures(root) if item['id'] == enclosure_id), None)
    if enclosure is None:
        raise ValueError('Enclosure is unavailable')
    bay = enclosure['elements']['Array Device Slot'].get(slot)
    if bay is None or not bay['supports_identify_light']:
        raise ValueError('Drive-bay identification is unavailable')
    # Both path components come from sysfs enumeration, never from client input.
    locate = root / enclosure['name'] / bay['descriptor'] / 'locate'
    expected = '1' if status == 'ON' else '0'
    locate.write_text(expected)
    if _read_text(locate) != expected:
        raise OSError('Drive-bay light did not accept the requested state')
