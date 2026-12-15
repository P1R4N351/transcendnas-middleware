# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
"""Generic enclosure API without model-specific layout claims."""

from middlewared.service import Service, filterable
from middlewared.service_exception import CallError
from middlewared.utils import filter_list
from middlewared.utils.enclosure_sysfs import generic_enclosures


class Enclosure2Service(Service):
    class Config:
        cli_namespace = 'storage.enclosure2'
        private = True

    @filterable(roles=['ENCLOSURE_READ'])
    def query(self, filters, options):
        return filter_list(generic_enclosures(), filters, options)

    def set_slot_status(self, data):
        raise CallError('Drive-bay identification is unavailable in this build')
