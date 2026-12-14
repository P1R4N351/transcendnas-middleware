# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Operator alerts for KMIP connection and key synchronization failures."""

from middlewared.alert.base import AlertCategory, AlertClass, AlertLevel, SimpleOneShotAlertClass


class KMIPConnectionFailedAlertClass(AlertClass, SimpleOneShotAlertClass):
    category = AlertCategory.KMIP
    level = AlertLevel.CRITICAL
    title = 'KMIP server connection failed'
    text = 'Unable to connect to KMIP server %(server)s: %(error)s.'
    deleted_automatically = False


class KMIPZFSDatasetsSyncFailureAlertClass(AlertClass, SimpleOneShotAlertClass):
    category = AlertCategory.KMIP
    level = AlertLevel.CRITICAL
    title = 'KMIP dataset key synchronization failed'
    text = 'Unable to synchronize keys for %(datasets)s ZFS datasets.'
    deleted_automatically = False


class KMIPSEDDisksSyncFailureAlertClass(AlertClass, SimpleOneShotAlertClass):
    category = AlertCategory.KMIP
    level = AlertLevel.CRITICAL
    title = 'KMIP disk key synchronization failed'
    text = 'Unable to synchronize keys for %(disks)s encrypted disks.'
    deleted_automatically = False


class KMIPSEDGlobalPasswordSyncFailureAlertClass(AlertClass, SimpleOneShotAlertClass):
    category = AlertCategory.KMIP
    level = AlertLevel.CRITICAL
    title = 'KMIP global disk password synchronization failed'
    text = 'Unable to synchronize the global encrypted-disk password.'
    deleted_automatically = False
