<!--
AI-NOTICE:Schema-Version=0.1
AI-NOTICE:License=LGPL-3.0 AND AGPL-3.0-or-later AND MPL-2.0
AI-NOTICE:Project=TranscendNAS
AI-NOTICE:Repository=https://github.com/P1R4N351/transcendnas-middleware
-->

# TranscendNAS middleware

Storage and system services for [TranscendNAS](https://github.com/P1R4N351/TranscendNAS).
This tree is the [geNASis](https://github.com/pi0n00r/genasis) middleware, itself
derived from TrueNAS Community Edition 25.04.2.6 source, with TranscendRAID
pools added. TranscendNAS is not affiliated with, endorsed by, or supported by
iXsystems or the TrueNAS project; references to TrueNAS identify source
provenance.

## TranscendRAID pools

A TranscendRAID pool combines drives of different sizes: each drive is cut
into zones, every zone is a Linux md RAID array across the drives that reach
it, and one Btrfs filesystem spans the arrays. It mounts at `/mnt/<name>`
beside ZFS pools, so NFS and SMB shares can use it. The engine is the
[`transcend-raid`](https://github.com/P1R4N351/transcend-raid) package.

| Method | Job | Purpose |
| --- | --- | --- |
| `transcendraid.pool.query` | | Pools with capacity, health and per-drive survivability |
| `transcendraid.pool.plan` | | Zone layout and protected capacity for attached disks or hypothetical sizes |
| `transcendraid.pool.create` | yes | New pool from two or more disks, `SDR` (one drive may fail) or `DDR` (two) |
| `transcendraid.pool.add_disk` | yes | Grow a pool with a disk of any size |
| `transcendraid.pool.remove_disk` | yes | Evacuate a drive and release it |
| `transcendraid.pool.replace_disk` | yes | Replace an attached or failed drive |
| `transcendraid.pool.set_redundancy` | yes | Convert between `SDR` and `DDR` online |
| `transcendraid.pool.reprotect` | yes | Rebuild degraded zones on the surviving drives |
| `transcendraid.pool.scrub` | yes | Btrfs checksum scrub |
| `transcendraid.pool.monitor` | yes | Health check with automatic re-protection |
| `transcendraid.pool.relayout` | yes | Split eligible zones to recover stranded capacity |
| `transcendraid.pool.destroy` | yes | Unmount, stop arrays, release verified partitions, and remove pool state |
| `transcendraid.pool.assemble` | yes | Assemble and mount a pool (supports `without_missing` after unclean degraded stop) |

Example from a shell on the appliance:

```sh
midclt call transcendraid.pool.plan '{"redundancy": "SDR", "disks": ["sdb", "sdc", "sdd"]}'
midclt call -j transcendraid.pool.create '{"name": "tank", "disks": ["sdb", "sdc", "sdd"]}'
midclt call transcendraid.pool.query '[["name", "=", "tank"]]' '{"get": true}'
```

The appliance also:

- treats disks that serve a TranscendRAID pool as in use, so ZFS pool
  creation and other TranscendRAID pools cannot take them. A drive that
  TranscendRAID has replaced or removed is released, unless a removal,
  reclaim, replace, reprotect, add, relayout or redundancy conversion is pending;
- refuses a ZFS pool name that a TranscendRAID pool already uses, and the
  reverse, since both mount under `/mnt`;
- accepts share paths under a mounted TranscendRAID pool;
- raises alerts for degraded, critical, unmounted pools and for capacity no
  partner drive can protect yet;
- runs engine operations in their own systemd units, so a middleware restart
  does not interrupt a rebuild or an evacuation;
- assembles and mounts TranscendRAID pools at boot from the `pool.post_import`
  hook, after the ZFS pools are imported and before the sharing services
  regenerate their exports.

## Tests

```sh
cd src/middlewared
PYTHONPATH=. python3 -m pytest middlewared/pytest/unit/plugins/transcendraid
```

## License

Inherited middleware source keeps its LGPLv3 terms; files authored for
geNASis keep their AGPL-3.0-or-later notices. Files authored for TranscendNAS
are MPL-2.0, as each file's header states. No file in this tree is subject to
separate Enterprise license terms.
