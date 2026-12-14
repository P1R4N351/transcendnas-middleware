# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=BSD-2-Clause
# AI-NOTICE:Project=genasis
# Copyright (c) iXsystems Inc. dba TrueNAS

"""Identify the local controller position from virtual or physical chassis data."""

from pathlib import Path
import re
import subprocess

from libsg3.ses import EnclosureDevice
from pyudev import Context
from ixhardware import PLATFORM_PREFIXES

from middlewared.service import Service
from middlewared.utils.functools_ import cache
from middlewared.plugins.enclosure_.ses_enclosures2 import get_ses_enclosures
from .ha_hardware import HA_HARDWARE


ENCLOSURES_ROOT = Path('/sys/class/enclosure')
MANUAL = ('MANUAL', 'MANUAL')


class EnclosureDetectionService(Service):
    class Config:
        namespace = 'failover.enclosure'
        private = True

    def _ipmi_response(self, args):
        try:
            result = subprocess.run(['ipmi-raw', *args], stdout=subprocess.PIPE)
        except OSError:
            return ''
        if result.returncode:
            return ''
        return (result.stdout or b'').decode(errors='replace').strip()

    def _zseries_node(self):
        try:
            entries = list(ENCLOSURES_ROOT.iterdir())
        except FileNotFoundError:
            return None
        for entry in entries:
            try:
                descriptor = EnclosureDevice(f'/dev/bsg/{entry.name}').get_element_descriptor()
            except OSError:
                continue
            if descriptor and HA_HARDWARE.ZSERIES_ENCLOSURE.value.search(descriptor):
                match = HA_HARDWARE.ZSERIES_NODE.value.search(descriptor)
                if match:
                    return match.group(1)
        return None

    @cache
    def detect(self):
        dmi = self.middleware.call_sync('system.dmidecode_info')
        product = dmi.get('system-product-name') or ''
        if not product:
            return MANUAL

        if dmi.get('system-manufacturer') == 'QEMU':
            serial = dmi.get('system-serial-number') or ''
            if serial.startswith('ha') or serial.endswith(('_c1', '_c2')):
                if serial[-1:] in ('1', '2'):
                    return 'IXKVM', 'A' if serial[-1] == '1' else 'B'
            return MANUAL

        if product == 'BHYVE':
            for device in Context().list_devices(subsystem='scsi_generic'):
                model = device.attributes.get('device/model')
                if isinstance(model, bytes):
                    model = model.decode(errors='replace')
                if model and model.strip() in ('TrueNAS_A', 'TrueNAS_B'):
                    return 'BHYVE', model.strip()[-1]
            return MANUAL

        if product.startswith('TRUENAS-F'):
            answer = self._ipmi_response(['0', '3c', '0e'])
            if answer[-1:] in ('0', '1'):
                return 'LAJOLLA2', 'A' if answer[-1] == '0' else 'B'
            return 'LAJOLLA2', 'MANUAL'

        if product.startswith('TRUENAS-H'):
            answer = self._ipmi_response(['0', '6', '52', 'b', 'b2', '9', '0'])
            try:
                active_bit = int(answer.split()[-1], 16) & 1
            except (IndexError, ValueError):
                return 'SUBLIGHT', 'MANUAL'
            return 'SUBLIGHT', 'A' if active_bit else 'B'

        if product.startswith('TRUENAS-Z'):
            node = self._zseries_node()
            return 'ECHOSTREAM', node or 'MANUAL'

        if not product.startswith(PLATFORM_PREFIXES):
            return MANUAL

        detected = MANUAL
        for enclosure in get_ses_enclosures(False):
            if enclosure.is_mseries:
                detected = ('ECHOWARP', 'MANUAL')
                if enclosure.product in ('4024Sp', '4024Ss'):
                    return 'ECHOWARP', 'A' if enclosure.product.endswith('p') else 'B'
            elif enclosure.is_xseries:
                detected = ('PUMA', 'MANUAL')
                sas_file = ENCLOSURES_ROOT / enclosure.pci / 'device/sas_address'
                try:
                    sas_address = int(sas_file.read_text().strip(), 16)
                except (OSError, ValueError):
                    continue
                elements = enclosure.elements.get('Enclosure Services Controller Electronics', {})
                for element in elements.values():
                    descriptor = element.get('descriptor') or ''
                    match = re.fullmatch(r'ESCE ([AB])_([0-9A-Fa-f]+)', descriptor.strip())
                    if match and int(match.group(2), 16) - 1 == sas_address:
                        return 'PUMA', match.group(1)
        return detected
