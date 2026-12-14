# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
# Copyright (c) iXsystems Inc. dba TrueNAS

"""Control R30 NVMe bay LEDs through the BMC's fixed controller wiring."""

from subprocess import run


CONTROLLERS = ('0xc0', '0xc2', '0xc4')
# Each position is a front bay, starting at one. The second item is its BMC bit.
BAYS = (
    (0, 0x01), (0, 0x04), (0, 0x10), (0, 0x40),
    (1, 0x01), (1, 0x04), (0, 0x02), (0, 0x08),
    (0, 0x20), (0, 0x80), (1, 0x02), (1, 0x08),
    (2, 0x04), (2, 0x01), (2, 0x08), (2, 0x02),
)


def slot_to_controller_and_bay_mapping(slot):
    if not isinstance(slot, int) or not 1 <= slot <= len(BAYS):
        raise ValueError(f'{slot!r} is invalid')
    bank, bit = BAYS[slot - 1]
    return CONTROLLERS[bank], f'0x{bit:02x}'


def led_status_mapping(status):
    if status in ('ON', 'IDENTIFY'):
        return '0x42'
    if status in ('OFF', 'CLEAR'):
        return '0x00'
    raise ValueError(f'{status!r} is invalid')


def _raw(*values):
    run(['ipmitool', 'raw', *values], check=False)


def set_slot_status(slot, status):
    controller, bay = slot_to_controller_and_bay_mapping(slot)
    led_status_mapping(status)

    _raw('0x30', '0x02', '0x00')
    _raw('0x06', '0x52', '0x07', '0xe6', '0x0', '0x4', '0x4')

    banks = CONTROLLERS if status in ('OFF', 'CLEAR') else (controller,)
    for bank in banks:
        prefix = ('0x06', '0x52', '0x07', bank, '0x00')
        _raw(*prefix, '0x3c', '0xff')
        _raw(*prefix, '0x42', '0x00' if status in ('OFF', 'CLEAR') else bay)
