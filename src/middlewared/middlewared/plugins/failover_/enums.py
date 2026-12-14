# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis

"""Stable failover reason identifiers and operator-facing explanations."""

from enum import StrEnum

__all__ = ('DisabledReasonsEnum',)


class DisabledReasonsEnum(StrEnum):
    NO_CRITICAL_INTERFACES = 'Mark at least one network interface as critical for failover.'
    MISMATCH_DISKS = 'The controllers report different disk counts.'
    MISMATCH_VERSIONS = 'The controllers run different software versions.'
    MISMATCH_NICS = 'The controllers have different network interfaces.'
    DISAGREE_VIP = 'The controllers disagree about virtual IP ownership.'
    NO_LICENSE = 'The peer controller is not recognized as HA-capable.'
    NO_FAILOVER = 'Failover is disabled by the administrator.'
    NO_PONG = 'The peer controller is unreachable over the heartbeat link.'
    NO_VOLUME = 'No configured pool is available for failover.'
    NO_VIP = 'Configure a virtual IP on at least one interface.'
    NO_SYSTEM_READY = 'The peer controller has not finished starting.'
    NO_FENCED = 'The fencing service is not running.'
    REM_FAILOVER_ONGOING = 'The peer controller is handling a failover event.'
    LOC_FAILOVER_ONGOING = 'This controller is handling a failover event.'
    NO_HEARTBEAT_IFACE = 'This controller has no heartbeat interface.'
    NO_CARRIER_ON_HEARTBEAT = 'The heartbeat interface has no link.'
    LOC_FIPS_REBOOT_REQ = 'Reboot this controller to apply its FIPS setting.'
    REM_FIPS_REBOOT_REQ = 'Reboot the peer controller to apply its FIPS setting.'
    LOC_SYSTEM_DATASET_MIGRATION_IN_PROGRESS = 'This controller is configuring its system dataset.'
    REM_SYSTEM_DATASET_MIGRATION_IN_PROGRESS = 'The peer controller is configuring its system dataset.'
