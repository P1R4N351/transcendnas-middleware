# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=MPL-2.0
# AI-NOTICE:Project=TranscendNAS
# AI-NOTICE:Repository=https://github.com/P1R4N351/transcendnas-middleware
# SPDX-License-Identifier: MPL-2.0
# Copyright (c) 2026 PiSCES - The Piranesi-Satraj Composite Expert System.
"""API models for TranscendRAID pools: mixed-size drives pooled on md RAID under one Btrfs filesystem."""
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from middlewared.api.base import BaseModel, query_result
from .common import QueryFilters, QueryOptions

__all__ = [
    'TranscendRAIDPoolEntry',
    'TranscendRAIDPoolQueryArgs', 'TranscendRAIDPoolQueryResult',
    'TranscendRAIDPoolPlanArgs', 'TranscendRAIDPoolPlanResult',
    'TranscendRAIDPoolCreateArgs', 'TranscendRAIDPoolCreateResult',
    'TranscendRAIDPoolAddDiskArgs', 'TranscendRAIDPoolAddDiskResult',
    'TranscendRAIDPoolRemoveDiskArgs', 'TranscendRAIDPoolRemoveDiskResult',
    'TranscendRAIDPoolReplaceDiskArgs', 'TranscendRAIDPoolReplaceDiskResult',
    'TranscendRAIDPoolSetRedundancyArgs', 'TranscendRAIDPoolSetRedundancyResult',
    'TranscendRAIDPoolAssembleOptions', 'TranscendRAIDPoolAssembleArgs', 'TranscendRAIDPoolAssembleResult',
    'TranscendRAIDPoolRelayoutArgs', 'TranscendRAIDPoolRelayoutResult',
    'TranscendRAIDPoolDestroy', 'TranscendRAIDPoolDestroyArgs', 'TranscendRAIDPoolDestroyResult',
    'TranscendRAIDPoolReprotectArgs', 'TranscendRAIDPoolReprotectResult',
    'TranscendRAIDPoolScrubArgs', 'TranscendRAIDPoolScrubResult',
    'TranscendRAIDPoolMonitorArgs', 'TranscendRAIDPoolMonitorResult',
]

TranscendRAIDPoolName = Annotated[str, StringConstraints(pattern=r'^[a-z][a-z0-9_-]{1,31}$')]
TranscendRAIDDiskName = Annotated[str, StringConstraints(pattern=r'^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$')]
TranscendRAIDDriveRef = Annotated[str, StringConstraints(pattern=r'^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$')]
TranscendRAIDRedundancy = Literal['SDR', 'DDR']


class TranscendRAIDPoolDrive(BaseModel):
    drive_id: str
    """TranscendRAID's identifier for the drive, such as `d0`."""
    path: str | None
    """Current device node, refreshed from the drive's partition labels."""
    disk: str | None
    """Kernel disk name, as used by `disk.query`."""
    size: int
    """Drive capacity in bytes."""
    status: str
    """Drive state as TranscendRAID reports it."""


class TranscendRAIDPoolZone(BaseModel):
    zone: int
    raid_level: str
    raid_devices: int
    device: str | None
    """md device node of the zone array."""
    degraded: bool
    sync_action: str | None


class TranscendRAIDPoolEntry(BaseModel):
    name: str
    mountpoint: str
    redundancy: TranscendRAIDRedundancy
    """`SDR` survives one drive loss, `DDR` survives two."""
    state: Literal['PROTECTED', 'DEGRADED', 'CRITICAL', 'RECOVERING', 'UNKNOWN']
    """`UNKNOWN` means the status report failed; `status_error` holds the reason."""
    mounted: bool
    raw: int
    """Sum of member drive capacities in bytes."""
    protected_usable: int
    """Capacity protected at the pool's redundancy level, in bytes."""
    used: int
    free_estimate: int
    unprotected: int
    """Capacity no partner drive can protect yet, in bytes. It is not part of the filesystem."""
    degraded_zones: int
    missing_zones: int
    pending_remove: bool
    """A planned drive removal is in progress or was interrupted."""
    pending_reclaim: bool
    scrub_due: list[int] = []
    """Zones awaiting a checksum scrub after a dirty degraded start."""
    relayout_gain: int = 0
    """Additional protected bytes available via `relayout`, or 0."""
    disks: list[str]
    """Disks that carry this pool's partitions."""
    drives: list[TranscendRAIDPoolDrive]
    zones: list[TranscendRAIDPoolZone]
    status_error: str | None
    details: dict
    """TranscendRAID's full status report."""


class TranscendRAIDPoolQueryArgs(BaseModel):
    filters: QueryFilters = []
    options: QueryOptions = QueryOptions()


TranscendRAIDPoolQueryResult = query_result(TranscendRAIDPoolEntry)


class TranscendRAIDPoolPlan(BaseModel):
    redundancy: TranscendRAIDRedundancy = 'SDR'
    disks: list[TranscendRAIDDiskName] = []
    """Disks whose capacities to plan with."""
    sizes: list[Annotated[int, Field(gt=0)]] = []
    """Additional hypothetical drive capacities in bytes."""


class TranscendRAIDPoolPlanArgs(BaseModel):
    data: TranscendRAIDPoolPlan


class TranscendRAIDPoolPlanResult(BaseModel):
    result: dict


class TranscendRAIDPoolCreate(BaseModel):
    name: TranscendRAIDPoolName
    redundancy: TranscendRAIDRedundancy = 'SDR'
    disks: Annotated[list[TranscendRAIDDiskName], Field(min_length=2, max_length=64)]
    force_wipe: bool = False
    """Erase existing partition tables and signatures on the selected disks."""


class TranscendRAIDPoolCreateArgs(BaseModel):
    data: TranscendRAIDPoolCreate


class TranscendRAIDPoolCreateResult(BaseModel):
    result: TranscendRAIDPoolEntry


class TranscendRAIDPoolAddDisk(BaseModel):
    disk: TranscendRAIDDiskName
    force_wipe: bool = False


class TranscendRAIDPoolAddDiskArgs(BaseModel):
    name: TranscendRAIDPoolName
    data: TranscendRAIDPoolAddDisk


class TranscendRAIDPoolAddDiskResult(BaseModel):
    result: TranscendRAIDPoolEntry


class TranscendRAIDPoolRemoveDisk(BaseModel):
    drive: TranscendRAIDDriveRef
    """Drive identifier such as `d2`, or the disk name of an attached member."""


class TranscendRAIDPoolRemoveDiskArgs(BaseModel):
    name: TranscendRAIDPoolName
    data: TranscendRAIDPoolRemoveDisk


class TranscendRAIDPoolRemoveDiskResult(BaseModel):
    result: TranscendRAIDPoolEntry


class TranscendRAIDPoolReplaceDisk(BaseModel):
    old: TranscendRAIDDriveRef
    """Drive identifier, or the disk name of an attached member."""
    new: TranscendRAIDDiskName
    force_wipe: bool = False


class TranscendRAIDPoolReplaceDiskArgs(BaseModel):
    name: TranscendRAIDPoolName
    data: TranscendRAIDPoolReplaceDisk


class TranscendRAIDPoolReplaceDiskResult(BaseModel):
    result: TranscendRAIDPoolEntry


class TranscendRAIDPoolSetRedundancy(BaseModel):
    redundancy: TranscendRAIDRedundancy


class TranscendRAIDPoolSetRedundancyArgs(BaseModel):
    name: TranscendRAIDPoolName
    data: TranscendRAIDPoolSetRedundancy


class TranscendRAIDPoolSetRedundancyResult(BaseModel):
    result: TranscendRAIDPoolEntry


class TranscendRAIDPoolAssembleOptions(BaseModel):
    without_missing: bool = False
    """Allow assembling a degraded pool after an unclean stop without a missing member."""


class TranscendRAIDPoolAssembleArgs(BaseModel):
    name: TranscendRAIDPoolName
    options: TranscendRAIDPoolAssembleOptions = TranscendRAIDPoolAssembleOptions()


class TranscendRAIDPoolAssembleResult(BaseModel):
    result: TranscendRAIDPoolEntry


class TranscendRAIDPoolRelayoutArgs(BaseModel):
    name: TranscendRAIDPoolName


class TranscendRAIDPoolRelayoutResult(BaseModel):
    result: TranscendRAIDPoolEntry


class TranscendRAIDPoolDestroy(BaseModel):
    confirm: bool = False
    """Set true to permanently unmount, stop arrays, release verified partitions, and delete pool state."""


class TranscendRAIDPoolDestroyArgs(BaseModel):
    name: TranscendRAIDPoolName
    data: TranscendRAIDPoolDestroy


class TranscendRAIDPoolDestroyResult(BaseModel):
    result: bool


class TranscendRAIDPoolReprotectArgs(BaseModel):
    name: TranscendRAIDPoolName


class TranscendRAIDPoolReprotectResult(BaseModel):
    result: dict
    """TranscendRAID's report of the repair."""


class TranscendRAIDPoolScrubArgs(BaseModel):
    name: TranscendRAIDPoolName


class TranscendRAIDPoolScrubResult(BaseModel):
    result: dict
    """TranscendRAID's report of the Btrfs checksum scrub."""


class TranscendRAIDPoolMonitorArgs(BaseModel):
    name: TranscendRAIDPoolName


class TranscendRAIDPoolMonitorResult(BaseModel):
    result: dict
    """TranscendRAID's health report. A degraded pool is re-protected when headroom allows."""
