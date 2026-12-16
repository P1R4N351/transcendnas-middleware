# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
"""Generic Linux sysfs enclosure inventory."""

import hashlib
from pathlib import Path


SYSFS_ENCLOSURES = Path('/sys/class/enclosure')
PRODUCT_NAME = Path('/sys/class/dmi/id/product_name')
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
    return number if number >= 0 else fallback


def _block_device(path):
    block = path / 'device' / 'block'
    try:
        names = sorted(p.name for p in block.iterdir() if p.name)
    except OSError:
        return None
    return names[0] if names else None


def _enclosure_id(name):
    return 'sysfs-' + hashlib.sha256(name.encode()).hexdigest()[:16]


MINI_R_ONBOARD_IDS = frozenset({'8:0:0:0', '16:0:0:0'})


def _mini_r_onboard_ids(devices):
    """Discover the Mini R's two AHCI SGPIO controllers across SCSI renumbering."""
    detected = frozenset(device.name for device in devices
                         if _read_text(device / 'device' / 'vendor') == 'AHCI'
                         and _read_text(device / 'device' / 'model') == 'SGPIO Enclosure')
    return detected if len(detected) == 2 else MINI_R_ONBOARD_IDS


def _mini_r_enclosure(enclosures, onboard_ids):
    """Present the two Mini R SGPIO controllers as its twelve front bays."""
    onboard = [item for item in enclosures if item['name'] in onboard_ids]
    if len(onboard) != 2 or sum(item['front_slots'] for item in onboard) != 12:
        return enclosures

    # SGPIO controller addresses are decimal SCSI tuples. Lexical sorting
    # would place controller 16 before controller 8 and move every bay.
    try:
        ordered = sorted(onboard, key=lambda item: tuple(int(part) for part in item['name'].split(':')))
    except ValueError:
        return enclosures
    slots = {}
    for item in ordered:
        for bay in (item['elements']['Array Device Slot'][key] for key in sorted(item['elements']['Array Device Slot'])):
            slots[len(slots) + 1] = bay

    return [{
        **ordered[0],
        # Retain the existing Mini R enclosure identity across the upgrade.
        'id': '3000000000000001',
        'name': 'AHCI SGPIOEnclosure 2.00',
        'model': 'MINI-R',
        'controller': True,
        'vendor': 'AHCI',
        'product': 'SGPIOEnclosure',
        'revision': '2.00',
        'front_slots': 12,
        'status': [next((value for value in ('UNRECOV', 'CRIT', 'NON-CRIT')
                         if any(value in item['status'] for item in ordered)), 'OK')],
        'elements': {'Array Device Slot': slots},
    }] + [item for item in enclosures if item['name'] not in onboard_ids]


def generic_enclosures(root=SYSFS_ENCLOSURES, product_name=None):
    """Read only kernel-enumerated bays. A missing class means no SES inventory."""
    if product_name is None:
        product_name = _read_text(PRODUCT_NAME)
    mini_r = product_name == "TRUENAS-MINI-R"
    try:
        devices = sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.name)
    except OSError:
        return []

    onboard_ids = _mini_r_onboard_ids(devices) if mini_r else frozenset()
    enclosures = []
    for device in devices:
        slots = {}
        conditions = set()
        try:
            children = sorted((p for p in device.iterdir() if p.is_dir()), key=lambda p: p.name)
        except OSError:
            continue
        onboard_mini_r = mini_r and device.name in onboard_ids
        for fallback, child in enumerate(children, 1):
            if not (child / 'slot').exists() and not (child / 'device').exists():
                continue
            number = _slot_number(child, fallback)
            raw_status = _read_text(child / 'status', 'unknown')
            dev = _block_device(child)
            # The Mini R SGPIO controllers enumerate three unused unknown
            # components in addition to its twelve physical drive bays.
            if onboard_mini_r and raw_status == 'unknown' and dev is None:
                continue
            if number in slots:
                continue
            status = SLOT_STATUS.get(raw_status, 'Unknown')
            conditions.add(ENCLOSURE_STATUS.get(raw_status, 'OK'))
            locate = child / 'locate'
            light_value = _read_text(locate, '')
            slots[number] = {
                'descriptor': child.name,
                'status': status,
                'dev': dev,
                'supports_identify_light': not onboard_mini_r and light_value in ('0', '1'),
                'drive_bay_light_status': None if onboard_mini_r else 'ON' if light_value == '1' else 'OFF' if light_value == '0' else None,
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
    return _mini_r_enclosure(enclosures, onboard_ids) if mini_r else enclosures


def set_generic_slot_light(enclosure_id, slot, status, root=SYSFS_ENCLOSURES, product_name=None):
    """Write a kernel-enumerated locate attribute and verify its readback."""
    if not isinstance(enclosure_id, str) or not isinstance(slot, int) or isinstance(slot, bool) or slot < 0:
        raise ValueError('Invalid enclosure or slot')
    if status not in ('ON', 'OFF', 'CLEAR'):
        raise ValueError('Invalid drive-bay light status')

    enclosure = next((item for item in generic_enclosures(root, product_name) if item['id'] == enclosure_id), None)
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
