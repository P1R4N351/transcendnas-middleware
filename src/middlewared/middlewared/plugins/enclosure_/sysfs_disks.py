# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=BSD-2-Clause
# AI-NOTICE:Project=genasis
# Copyright (c) iXsystems Inc. dba TrueNAS

"""Read enclosure slot data and operate its locate indicator through sysfs."""

from dataclasses import dataclass
from pathlib import Path

from .enums import ControllerModels


ENCLOSURES_ROOT = Path('/sys/class/enclosure')


@dataclass(slots=True, frozen=True, kw_only=True)
class BaseDev:
    name: str | None = None
    locate: str | None = None


def map_disks_to_enclosure_slots(enc) -> dict[int, BaseDev]:
    """Map each slot file to its block device and locate state."""
    slots = {}
    for entry in (ENCLOSURES_ROOT / enc.pci).iterdir():
        if not entry.is_dir() or (enc.is_hseries and entry.name in {'4', '5', '6', '7'}):
            continue
        try:
            number = int((entry / 'slot').read_text().strip())
        except (FileNotFoundError, NotADirectoryError, ValueError):
            continue

        try:
            disk = next((entry / 'device/block').iterdir()).name
        except (FileNotFoundError, StopIteration):
            disk = None

        try:
            locate = 'ON' if (entry / 'locate').read_text().strip() == '1' else 'OFF'
        except FileNotFoundError:
            locate = None

        slots[number] = BaseDev(name=disk, locate=locate)
    return slots


def toggle_enclosure_slot_identifier(sysfs_path, slot, action, by_dirname=False, model=None):
    """Set a bay's locate indicator using its slot file or directory name."""
    enclosure = Path(sysfs_path)
    if not enclosure.exists():
        raise FileNotFoundError(f'Enclosure path {sysfs_path!r} not found')

    requested = str(int(slot))
    hseries = {ControllerModels.H10.value, ControllerModels.H20.value, ControllerModels.H30.value}
    if model in hseries and requested in {'4', '5', '6', '7'}:
        requested = str(int(requested) + 8)
        by_dirname = True

    if by_dirname:
        chosen = enclosure / requested
        if not chosen.is_dir():
            raise FileNotFoundError(f'Slot {slot!r} not found')
    else:
        chosen = None
        for entry in enclosure.iterdir():
            if not entry.is_dir():
                continue
            try:
                if (entry / 'slot').read_text().strip() == requested:
                    chosen = entry
                    break
            except (FileNotFoundError, NotADirectoryError):
                continue
        if chosen is None:
            raise FileNotFoundError(f'Slot {slot!r} not found')

    if action in ('CLEAR', 'OFF'):
        value = '0'
    elif action == 'ON':
        value = '1'
    else:
        raise ValueError(f'Invalid locate action {action!r}')
    (chosen / 'locate').write_text(value)
