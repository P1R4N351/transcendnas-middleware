# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=MPL-2.0
# AI-NOTICE:Project=TranscendNAS
# AI-NOTICE:Repository=https://github.com/P1R4N351/transcendnas-middleware
# SPDX-License-Identifier: MPL-2.0
# Copyright (c) 2026 PiSCES - The Piranesi-Satraj Composite Expert System.
"""Find the disks and md arrays that belong to a TranscendRAID pool.

TranscendRAID names every partition it creates ``<pool>_d<N>_p<M>`` in the
GPT and every zone array ``/dev/md/<pool>_z<K>``. Reading those names from
udev's links answers "which disks does this pool own" without running the
tool, so disk listings stay fast. Nothing here imports middlewared.
"""
import os
import re

BY_PARTLABEL = '/dev/disk/by-partlabel'
MD_DIR = '/dev/md'
SYS_CLASS_BLOCK = '/sys/class/block'
SYS_BLOCK = '/sys/block'
LABEL_SUFFIX_RE = re.compile(r'^d[0-9]{1,4}_p[0-9]{1,3}$')
ZONE_SUFFIX_RE = re.compile(r'^z[0-9]{1,3}$')
# Upper bound on links read from one udev directory.
MAX_LINKS = 8192
SYNC_ACTIONS = ('resync', 'recover', 'reshape', 'check', 'repair')


def _bounded_listdir(path):
    try:
        entries = os.listdir(path)
    except FileNotFoundError:
        return []
    if len(entries) > MAX_LINKS:
        raise RuntimeError(f'{path} holds {len(entries)} entries, more than the {MAX_LINKS} expected')
    return sorted(entries)


def pool_partitions(pool, by_partlabel=BY_PARTLABEL):
    """Return {partition label: kernel partition name} for one pool."""
    prefix = f'{pool}_'
    partitions = {}
    for label in _bounded_listdir(by_partlabel):
        if not label.startswith(prefix) or not LABEL_SUFFIX_RE.fullmatch(label[len(prefix):]):
            continue
        target = os.path.realpath(os.path.join(by_partlabel, label))
        if target.startswith('/dev/'):
            partitions[label] = os.path.basename(target)
    return partitions


def parent_disk(partition, sys_class_block=SYS_CLASS_BLOCK):
    """Return the whole-disk kernel name that holds ``partition``, or None."""
    node = os.path.realpath(os.path.join(sys_class_block, partition))
    if not os.path.exists(os.path.join(node, 'partition')):
        return None
    return os.path.basename(os.path.dirname(node))


def label_drive_id(pool, label):
    """Return the drive id (``d3``) a ``<pool>_d3_p2`` label names."""
    return label[len(pool) + 1:].split('_', 1)[0]


def pool_disks(pool, exclude=frozenset(), by_partlabel=BY_PARTLABEL, sys_class_block=SYS_CLASS_BLOCK):
    """Return the set of disk names carrying a partition of ``pool``, skipping drive ids in ``exclude``."""
    disks = set()
    for label, partition in pool_partitions(pool, by_partlabel).items():
        if label_drive_id(pool, label) in exclude:
            continue
        disk = parent_disk(partition, sys_class_block)
        if disk is not None:
            disks.add(disk)
    return disks


def disks_by_pool(pools, exclude=None, by_partlabel=BY_PARTLABEL, sys_class_block=SYS_CLASS_BLOCK):
    """Return {disk name: pool name} for every listed pool.

    ``exclude`` maps a pool name to drive ids to skip. A disk that carries
    partitions of two pools is reported for the first pool in ``pools``
    order; either way it is in use.
    """
    exclude = exclude or {}
    owners = {}
    for pool in pools:
        for disk in sorted(pool_disks(pool, exclude.get(pool, frozenset()), by_partlabel, sys_class_block)):
            owners.setdefault(disk, pool)
    return owners


def zone_arrays(pool, md_dir=MD_DIR):
    """Return the kernel md names (``md127``) of the pool's assembled zones."""
    prefix = f'{pool}_'
    arrays = []
    for link in _bounded_listdir(md_dir):
        if not link.startswith(prefix) or not ZONE_SUFFIX_RE.fullmatch(link[len(prefix):]):
            continue
        target = os.path.realpath(os.path.join(md_dir, link))
        if target.startswith('/dev/'):
            arrays.append(os.path.basename(target))
    return arrays


def sync_percent(md_name, sys_block=SYS_BLOCK):
    """Return how far an md array's current resync or rebuild has gone, or None when idle."""
    md_sysfs = os.path.join(sys_block, md_name, 'md')
    try:
        with open(os.path.join(md_sysfs, 'sync_action')) as f:
            action = f.read().strip()
        with open(os.path.join(md_sysfs, 'sync_completed')) as f:
            completed = f.read().strip()
    except FileNotFoundError:
        return None
    if action not in SYNC_ACTIONS:
        return None
    done, sep, total = completed.partition('/')
    if not sep:
        return 0.0
    try:
        done_sectors, total_sectors = int(done.strip()), int(total.strip())
    except ValueError:
        return 0.0
    if total_sectors <= 0:
        return 0.0
    return min(100.0, 100.0 * done_sectors / total_sectors)


def pool_sync_percent(pool, md_dir=MD_DIR, sys_block=SYS_BLOCK):
    """Return the least-advanced sync among the pool's zones, or None when none is syncing."""
    syncing = [p for p in (sync_percent(md, sys_block) for md in zone_arrays(pool, md_dir)) if p is not None]
    return min(syncing) if syncing else None
