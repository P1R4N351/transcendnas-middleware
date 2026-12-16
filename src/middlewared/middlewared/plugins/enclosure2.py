# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
"""Generic enclosure API without model-specific layout claims."""

from middlewared.api import api_method
from middlewared.api.current import EnclosureSetSlotStatusArgs, EnclosureSetSlotStatusResult
from middlewared.service import Service, filterable
from middlewared.service_exception import CallError
from middlewared.utils import filter_list
from middlewared.utils.enclosure_sysfs import generic_enclosures, set_generic_slot_light


class Enclosure2Service(Service):
    class Config:
        cli_namespace = 'storage.enclosure2'
        private = True

    @filterable(roles=['ENCLOSURE_READ'])
    async def query(self, filters, options):
        labels = await self.middleware.call('enclosure.label.get_all')
        enclosures = await self.middleware.run_in_thread(generic_enclosures)
        for enclosure in enclosures:
            enclosure['label'] = labels.get(enclosure['id'], '')
        return filter_list(enclosures, filters, options)

    @api_method(EnclosureSetSlotStatusArgs, EnclosureSetSlotStatusResult, roles=['ENCLOSURE_WRITE'])
    def set_slot_status(self, data):
        try:
            set_generic_slot_light(data['enclosure_id'], data['slot'], data['status'])
        except (ValueError, OSError) as error:
            raise CallError(str(error)) from error
