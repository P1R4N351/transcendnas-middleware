# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

from ixhardware import TRUENAS_UNKNOWN, get_chassis_hardware

from middlewared.plugins.truecommand.enums import Status as TrueCommandStatus
from middlewared.service import cli_private, job, private, Service
from middlewared.utils.functools_ import cache
from middlewared.api.current import (
    TrueNASSetProductionArgs, TrueNASSetProductionResult,
    TrueNASIsProductionArgs, TrueNASIsProductionResult,
    TrueNASAcceptEULAArgs, TrueNASAcceptEULAResult,
    TrueNASIsEULAAcceptedArgs, TrueNASIsEULAAcceptedResult,
    TrueNASGetEULAArgs, TrueNASGetEULAResult,
    TrueNASIsIXHardwareArgs, TrueNASIsIXHardwareResult,
    TrueNASGetChassisHardwareArgs, TrueNASGetChassisHardwareResult,
    TrueNASManagedByTruecommandArgs, TrueNASManagedByTruecommandResult
)
from middlewared.api import api_method

class TrueNASService(Service):

    class Config:
        cli_namespace = 'system.truenas'

    @api_method(
        TrueNASManagedByTruecommandArgs,
        TrueNASManagedByTruecommandResult,
        authentication_required=False,
    )
    async def managed_by_truecommand(self):
        """
        Returns whether TrueNAS is being managed by TrueCommand
        """
        # NOTE: This endpoint doesn't require authentication because
        # it is used by UI on the login page
        return TrueCommandStatus(
            (await self.middleware.call('truecommand.config'))['status']
        ) == TrueCommandStatus.CONNECTED

    @api_method(TrueNASGetChassisHardwareArgs, TrueNASGetChassisHardwareResult, roles=['READONLY_ADMIN'])
    @cli_private
    @cache
    async def get_chassis_hardware(self):
        """
        Returns what type of hardware this is, detected from dmidecode.
        """
        dmi = await self.middleware.call('system.dmidecode_info_internal')
        return get_chassis_hardware(dmi)

    @api_method(TrueNASIsIXHardwareArgs, TrueNASIsIXHardwareResult, roles=['READONLY_ADMIN'])
    async def is_ix_hardware(self):
        """
        Return a boolean value on whether this is hardware that iXsystems sells.
        """
        return await self.get_chassis_hardware() != TRUENAS_UNKNOWN

    @api_method(TrueNASGetEULAArgs, TrueNASGetEULAResult, roles=['READONLY_ADMIN'])
    @cli_private
    def get_eula(self):
        """
        Legacy API compatibility. Return license information, not an EULA.
        """
        return (
            '<p>geNASis is an independent storage appliance project. Components are '
            'distributed under their respective licenses. Consult the source license '
            'files and installed package copyright notices for the applicable terms.</p>'
        )

    @api_method(TrueNASIsEULAAcceptedArgs, TrueNASIsEULAAcceptedResult, roles=['READONLY_ADMIN'])
    @cli_private
    def is_eula_accepted(self):
        """
        Legacy API compatibility; no appliance-wide acceptance is required.
        """
        return True

    @api_method(TrueNASAcceptEULAArgs, TrueNASAcceptEULAResult, roles=['FULL_ADMIN'])
    def accept_eula(self):
        """
        Legacy API compatibility.
        """
        return None

    @private
    def unaccept_eula(self):
        return None

    @api_method(TrueNASIsProductionArgs, TrueNASIsProductionResult, roles=['READONLY_ADMIN'])
    async def is_production(self):
        """
        Returns if system is marked as production.
        """
        return await self.middleware.call('keyvalue.get', 'truenas:production', False)

    @api_method(TrueNASSetProductionArgs, TrueNASSetProductionResult, roles=['FULL_ADMIN'])
    @job()
    async def set_production(self, job, production, attach_debug):
        """
        Sets system production state and optionally sends initial debug.
        """
        was_production = await self.is_production()
        await self.middleware.call('keyvalue.set', 'truenas:production', production)

        if not was_production and production:
            serial = (await self.middleware.call('system.dmidecode_info'))["system-serial-number"]
            return await job.wrap(await self.middleware.call('support.new_ticket', {
                "title": f"System has been just put into production ({serial})",
                "body": "This system has been just put into production",
                "attach_debug": attach_debug,
                "category": "Installation/Setup",
                "criticality": "Inquiry",
                "environment": "Production",
                "name": "Automatic Alert",
                "email": "auto-support@ixsystems.com",
                "phone": "-",
            }))
