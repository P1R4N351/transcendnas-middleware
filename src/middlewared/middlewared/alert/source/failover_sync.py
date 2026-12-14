# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Operator alerts for failed HA configuration and key synchronization."""

from middlewared.alert.base import (
    Alert, AlertCategory, AlertClass, AlertLevel, OneShotAlertClass, SimpleOneShotAlertClass,
)
from middlewared.utils import ProductType


class FailoverSyncFailedAlertClass(AlertClass, SimpleOneShotAlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'HA configuration synchronization failed'
    text = 'Configuration did not reach the other controller after %(mins)d minutes. Run Sync to Peer.'
    products = (ProductType.ENTERPRISE,)

    async def create(self, args):
        return Alert(self.__class__, {'mins': args['mins']})

    async def delete(self, alerts, query):
        return []


class FailoverKeysSyncFailedAlertClass(AlertClass, SimpleOneShotAlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'HA encryption key synchronization failed'
    text = 'Encryption keys did not reach the other controller. Run Sync to Peer.'
    products = (ProductType.ENTERPRISE,)
    deleted_automatically = False


class FailoverKMIPKeysSyncFailedAlertClass(AlertClass, OneShotAlertClass):
    category = AlertCategory.HA
    level = AlertLevel.CRITICAL
    title = 'HA KMIP key synchronization failed'
    text = 'KMIP keys did not reach the other controller: %(error)s. Run Sync to Peer.'
    products = (ProductType.ENTERPRISE,)
    deleted_automatically = False

    async def create(self, args):
        return Alert(self.__class__, args)

    async def delete(self, alerts, query):
        return []
