# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
# Copyright (c) iXsystems Inc. dba TrueNAS

"""Enclosure inventory and drive-bay identification service."""

import errno

from middlewared.schema import Dict, Int, Str, accepts
from middlewared.service import Service, filterable
from middlewared.service_exception import CallError, MatchNotFound, ValidationError
from middlewared.utils import filter_list

from .constants import SUPPORTS_IDENTIFY_KEY
from .enums import JbofModels
from .fseries_drive_identify import InsufficientPrivilege, set_slot_status as fseries_set_slot_status
from .jbof_enclosures import map_jbof, set_slot_status as jbof_set_slot_status
from .map2 import combine_enclosures
from .nvme2 import map_nvme
from .r30_drive_identify import set_slot_status as r30_set_slot_status
from .ses_enclosures2 import get_ses_enclosures
from .sysfs_disks import toggle_enclosure_slot_identifier


class Enclosure2Service(Service):
    class Config:
        cli_namespace = 'storage.enclosure2'
        private = True

    def get_ses_enclosures(self):
        return get_ses_enclosures()

    async def map_jbof(self, jbof_qry=None):
        if jbof_qry is None:
            jbof_qry = await self.middleware.call('jbof.query')
        return await map_jbof(jbof_qry)

    def map_nvme(self):
        return map_nvme()

    def get_original_disk_slot(self, slot, enc_info):
        bay = enc_info['elements']['Array Device Slot'].get(slot)
        if bay is None:
            return None, False
        return bay['original']['slot'], bool(bay[SUPPORTS_IDENTIFY_KEY])

    @accepts(Dict(
        Str('enclosure_id', required=True),
        Int('slot', required=True),
        Str('status', required=True, enum=['CLEAR', 'ON', 'OFF']),
    ), roles=['ENCLOSURE_WRITE'])
    def set_slot_status(self, data):
        try:
            enclosure = self.middleware.call_sync(
                'enclosure2.query', [['id', '=', data['enclosure_id']]], {'get': True},
            )
        except MatchNotFound as exc:
            raise ValidationError(
                'enclosure2.set_slot_status', f'Enclosure with id: {data["enclosure_id"]} not found',
            ) from exc

        enclosure_id = enclosure['id']
        slot = data['slot']
        status = data['status']
        if enclosure_id.endswith('_nvme_enclosure'):
            if enclosure_id.startswith('r30'):
                return r30_set_slot_status(slot, status)
            if enclosure_id.startswith(('f60', 'f100', 'f130')):
                try:
                    return fseries_set_slot_status(slot, status)
                except InsufficientPrivilege:
                    if self.middleware.call_sync('failover.licensed'):
                        return self.middleware.call_sync(
                            'failover.call_remote', 'enclosure2.set_slot_status', [data],
                            {'raise_connect_error': False},
                        )
                return
            return

        if enclosure['model'] == JbofModels.ES24N.name:
            return self.middleware.call_sync(
                'enclosure2.jbof_set_slot_status', enclosure_id, slot, status,
            )

        if enclosure['pci'] is None:
            raise ValidationError('enclosure2.set_slot_status', 'Unable to determine PCI address for enclosure')
        original_slot, supported = self.get_original_disk_slot(slot, enclosure)
        if original_slot is None:
            raise ValidationError('enclosure2.set_slot_status', f'Slot {slot} not found in enclosure')
        if not supported:
            raise ValidationError('enclosure2.set_slot_status', f'Slot {slot} does not support identification')

        try:
            toggle_enclosure_slot_identifier(
                f"/sys/class/enclosure/{enclosure['pci']}", original_slot, status, False, enclosure['model'],
            )
        except FileNotFoundError as exc:
            raise CallError(f'Slot {slot!r} not found', errno.ENOENT) from exc

    async def jbof_set_slot_status(self, ident, slot, status):
        return await jbof_set_slot_status(ident, slot, status)

    @filterable(roles=['ENCLOSURE_READ'])
    def query(self, filters, options):
        if not self.middleware.call_sync('truenas.is_ix_hardware'):
            return []

        labels = self.middleware.call_sync('enclosure.label.get_all')
        sources = (
            self.get_ses_enclosures(),
            self.map_nvme(),
            self.middleware.call_sync('enclosure2.map_jbof'),
        )
        enclosures = []
        for source in sources:
            for enclosure in source:
                if enclosure.pop('should_ignore'):
                    continue
                enclosure['label'] = labels.get(enclosure['id']) or enclosure['name']
                enclosures.append(enclosure)
        combine_enclosures(enclosures)
        enclosures.sort(key=lambda entry: (not entry['controller'], entry['id']))
        return filter_list(enclosures, filters, options)
