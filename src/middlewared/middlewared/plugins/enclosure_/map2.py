# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
# Copyright (c) iXsystems Inc. dba TrueNAS

"""Present split head-unit drive bays as one enclosure."""

from pathlib import Path
import re

from .constants import HEAD_UNIT_DISK_SLOT_START_NUMBER
from .enums import ControllerModels, JbofModels


FLASH_HEADS = tuple(model.value for model in (
    ControllerModels.F60, ControllerModels.F100, ControllerModels.F130, ControllerModels.R30,
))
PCI_ADDRESS = re.compile(r'^0000:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]$')
ENCLOSURE_ROOT = Path('/sys/class/enclosure')


def to_ignore(enclosure):
    model = enclosure['model']
    return (
        not enclosure['controller']
        or model.startswith(FLASH_HEADS)
        or model in {item.name for item in JbofModels}
    )


def _r40_bus(pci):
    """Find the controller PCI address in a resolved sysfs enclosure path."""
    try:
        parts = (ENCLOSURE_ROOT / pci).resolve(strict=True).parts
    except OSError:
        return None
    return next((part for part in parts if PCI_ADDRESS.fullmatch(part)), None)


def _r40_head(enclosures, indexes):
    first, second = indexes[:2]
    bus_first = _r40_bus(enclosures[first]['pci'])
    bus_second = _r40_bus(enclosures[second]['pci'])
    if bus_first and bus_second and bus_first != bus_second:
        if bus_first == '0000:19:00.0' and bus_second == '0000:68:00.0':
            return first, second
        return second, first
    if int(enclosures[first]['id'], 16) < int(enclosures[second]['id'], 16):
        return first, second
    return second, first


def combine_enclosures(enclosures):
    """Merge split drive-slot maps into their head unit in place."""
    eligible = [i for i, enclosure in enumerate(enclosures) if not to_ignore(enclosure)]
    if not eligible:
        return

    r40 = [i for i in eligible if enclosures[i]['model'] == ControllerModels.R40.value]
    head = None
    secondary = None
    if len(r40) >= 2:
        head, secondary = _r40_head(enclosures, r40)
    else:
        head = next((i for i in eligible if enclosures[i]['elements'].get('Array Device Slot', {}).get(
            HEAD_UNIT_DISK_SLOT_START_NUMBER
        )), None)
    if head is None:
        return

    head_slots = enclosures[head]['elements'].setdefault('Array Device Slot', {})
    consumed = []
    for index in eligible:
        if index == head:
            continue
        slots = enclosures[index]['elements'].get('Array Device Slot', {})
        if index == secondary:
            # The second R40 expander exposes its own local 1-24 numbering.
            mapped = {slot + 24 if isinstance(slot, int) and 1 <= slot <= 24 else slot: info
                      for slot, info in slots.items()}
        else:
            mapped = slots
        head_slots.update(mapped)
        consumed.append(index)

    enclosures[head]['elements']['Array Device Slot'] = dict(sorted(head_slots.items()))
    for index in sorted(consumed, reverse=True):
        enclosures.pop(index)
