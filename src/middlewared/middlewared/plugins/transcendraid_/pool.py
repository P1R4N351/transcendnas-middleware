# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=MPL-2.0
# AI-NOTICE:Project=TranscendNAS
# AI-NOTICE:Repository=https://github.com/P1R4N351/transcendnas-middleware
# SPDX-License-Identifier: MPL-2.0
# Copyright (c) 2026 PiSCES - The Piranesi-Satraj Composite Expert System.
"""TranscendRAID pools: mixed-size drives pooled on md RAID zones under one Btrfs filesystem.

The TranscendRAID engine (the ``transcend-raid`` package) does the storage
work; this service validates requests against the rest of the appliance,
runs the engine and reports its results. Every pool mounts at ``/mnt/<name>``
so shares can use it like a ZFS pool.
"""
import asyncio
import os
import shutil
import subprocess
import time

from middlewared.api import api_method
from middlewared.api.current import (
    TranscendRAIDPoolQueryArgs, TranscendRAIDPoolQueryResult,
    TranscendRAIDPoolPlanArgs, TranscendRAIDPoolPlanResult,
    TranscendRAIDPoolCreateArgs, TranscendRAIDPoolCreateResult,
    TranscendRAIDPoolAddDiskArgs, TranscendRAIDPoolAddDiskResult,
    TranscendRAIDPoolRemoveDiskArgs, TranscendRAIDPoolRemoveDiskResult,
    TranscendRAIDPoolReplaceDiskArgs, TranscendRAIDPoolReplaceDiskResult,
    TranscendRAIDPoolSetRedundancyArgs, TranscendRAIDPoolSetRedundancyResult,
    TranscendRAIDPoolAssembleArgs, TranscendRAIDPoolAssembleResult,
    TranscendRAIDPoolRelayoutArgs, TranscendRAIDPoolRelayoutResult,
    TranscendRAIDPoolDestroyArgs, TranscendRAIDPoolDestroyResult,
    TranscendRAIDPoolReprotectArgs, TranscendRAIDPoolReprotectResult,
    TranscendRAIDPoolScrubArgs, TranscendRAIDPoolScrubResult,
    TranscendRAIDPoolMonitorArgs, TranscendRAIDPoolMonitorResult,
)
from middlewared.service import CallError, Service, ValidationErrors, job, private
from middlewared.utils import filter_list, run

from . import cli, membership

# Seconds between md sync samples while a long TranscendRAID operation runs.
PROGRESS_POLL_SEC = 5
# Thirty days of samples. An operation still running after that is awaited without progress updates.
MAX_PROGRESS_POLLS = 30 * 24 * 60 * 60 // PROGRESS_POLL_SEC
# Bound on assembling one pool at boot; assembly waits on udev and mdadm, not on data movement.
ASSEMBLE_TIMEOUT_SEC = 600
SYSTEMD_RUN = '/usr/bin/systemd-run'
SYSTEMCTL = '/usr/bin/systemctl'
TIMER_TEMPLATES = ('transcendraid-monitor@{}.timer', 'transcendraid-scrub@{}.timer')
UNIT_RUN_DIR = '/run/transcendraid'
MAX_UNIT_DIRS = 256


def _pool_lock(args):
    first = args[0] if args else ''
    name = first.get('name', '') if isinstance(first, dict) else first
    return f'transcendraid_pool_{name}'


def _drive_arg(ref):
    """TranscendRAID accepts a drive identifier (``d2``) or a device path."""
    return ref if cli.DRIVE_ID_RE.fullmatch(ref) else f'/dev/{ref}'


class TranscendRAIDPoolService(Service):

    class Config:
        namespace = 'transcendraid.pool'
        cli_namespace = 'storage.transcendraid'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Units whose run_operation call has not yet read their output; the sweep leaves them alone.
        self._units_in_flight = set()

    @private
    def require_engine(self):
        if not os.access(cli.TRANSCENDRAID_BIN, os.X_OK):
            raise CallError(f'TranscendRAID is not installed: {cli.TRANSCENDRAID_BIN} is missing')

    @private
    async def run_tool(self, command, pool=None, options=(), timeout=None):
        """Run a short TranscendRAID command in this process and return its JSON report."""
        await self.middleware.run_in_thread(self.require_engine)
        argv = cli.build_argv(command, pool=pool, options=options)
        try:
            proc = await run(argv, check=False, encoding='utf-8', errors='replace', timeout=timeout)
        except subprocess.TimeoutExpired:
            raise CallError(f'TranscendRAID {command}: no result after {timeout} seconds')
        result = cli.CliResult(proc.returncode, proc.stdout or '', proc.stderr or '')
        try:
            return cli.decode(result)
        except cli.TranscendRAIDCliError as e:
            raise CallError(f'TranscendRAID {command}: {e}')

    @private
    def _sweep_finished_units(self, in_flight=frozenset(), run_dir=UNIT_RUN_DIR):
        """Unload finished transient units left by an earlier middleware process and remove their output.

        A unit finished once its process has ended, including a successful one
        that RemainAfterExit keeps active. Units in ``in_flight`` belong to a
        run_operation call that has not read its output yet.
        """
        assert isinstance(run_dir, str) and run_dir, 'run_dir must be non-empty'
        if not os.path.isdir(run_dir):
            return 0
        removed = 0
        for name in sorted(os.listdir(run_dir))[:MAX_UNIT_DIRS]:
            path = os.path.join(run_dir, name)
            if name in in_flight or not os.path.isdir(path):
                continue
            proc = subprocess.run(
                [SYSTEMCTL, 'show', '-p', cli.UNIT_PROPERTIES, name], capture_output=True, text=True, check=False,
            )
            if not cli.unit_outcome(cli.parse_unit_properties(proc.stdout))[0]:
                continue
            for verb in ('stop', 'reset-failed'):
                # Result ignored: a unit that is already stopped or unloaded makes these fail harmlessly.
                subprocess.run([SYSTEMCTL, verb, name], capture_output=True, text=True, check=False)
            shutil.rmtree(path, ignore_errors=True)
            removed += 1
        return removed

    @private
    def _prepare_unit_dir(self, unit):
        """Create a mode-0700 directory and mode-0600 stdout/stderr files under UNIT_RUN_DIR."""
        assert unit and '/' not in unit, 'unit name must be a single segment'
        os.makedirs(UNIT_RUN_DIR, mode=0o700, exist_ok=True)
        out_dir = os.path.join(UNIT_RUN_DIR, unit)
        os.makedirs(out_dir, mode=0o700, exist_ok=True)
        out_path, err_path = os.path.join(out_dir, 'stdout.json'), os.path.join(out_dir, 'stderr.log')
        for path in (out_path, err_path):
            fd = os.open(path, os.O_CREAT | os.O_WRONLY, 0o600)
            os.close(fd)
        return out_dir, out_path, err_path

    @private
    async def _poll_unit(self, job, pool, unit, description):
        """Wait for a transient systemd unit while reporting md sync progress."""
        assert pool and unit, 'pool and unit must be non-empty'
        for _poll in range(MAX_PROGRESS_POLLS):
            state_proc = await run(
                [SYSTEMCTL, 'show', '-p', cli.UNIT_PROPERTIES, unit],
                check=False, encoding='utf-8', errors='replace',
            )
            finished, returncode = cli.unit_outcome(cli.parse_unit_properties(state_proc.stdout))
            if finished:
                return (-1 if returncode is None else returncode), True
            percent = await self.middleware.run_in_thread(membership.pool_sync_percent, pool)
            if percent is not None:
                job.set_progress(10 + int(percent * 0.85), f'{description}: md sync {percent:.1f}%')
            await asyncio.sleep(PROGRESS_POLL_SEC)
        return -1, False

    @private
    def _read_unit_file(self, path):
        try:
            with open(path, encoding='utf-8', errors='replace') as fh:
                return fh.read()
        except OSError:
            return ''

    @private
    async def run_operation(self, job, command, pool, options=(), *, alert_ok=False, description=''):
        """Run a TranscendRAID operation in a transient systemd unit with restart-safe file output.

        The unit is not collected automatically: systemd unloads a collected unit
        as soon as it fails, and ``systemctl show`` then reports exit status 0.
        It stays loaded until its exit status and output have been read, then is
        stopped and reset here.
        """
        await self.middleware.run_in_thread(self.require_engine)
        await self.middleware.run_in_thread(self._sweep_finished_units, frozenset(self._units_in_flight))
        argv = cli.build_argv(command, pool=pool, options=options)
        unit = f'transcendraid-{pool}-{command}-{time.monotonic_ns()}'
        unit_finished = False
        self._units_in_flight.add(unit)
        try:
            out_dir, out_path, err_path = await self.middleware.run_in_thread(self._prepare_unit_dir, unit)
            detached = [
                SYSTEMD_RUN, '--quiet', f'--unit={unit}',
                f'--property=StandardOutput=file:{out_path}',
                f'--property=StandardError=file:{err_path}',
                '--property=RemainAfterExit=yes', '--', *argv,
            ]
            job.set_progress(5, description)
            launch = await run(detached, check=False, encoding='utf-8', errors='replace')
            if launch.returncode != 0:
                unit_finished = True
                raise CallError(f'TranscendRAID {command}: failed to start unit: {(launch.stderr or "").strip()}')
            rc, unit_finished = await self._poll_unit(job, pool, unit, description)
            stdout = await self.middleware.run_in_thread(self._read_unit_file, out_path)
            stderr = await self.middleware.run_in_thread(self._read_unit_file, err_path)
        finally:
            if unit_finished:
                for verb in ('stop', 'reset-failed'):
                    # Result ignored: reset-failed fails harmlessly for a unit that did not fail.
                    await run([SYSTEMCTL, verb, unit], check=False, encoding='utf-8', errors='replace')
                shutil.rmtree(out_dir, ignore_errors=True)
            self._units_in_flight.discard(unit)
        try:
            report = cli.decode(cli.CliResult(rc, stdout, stderr), alert_ok=alert_ok)
        except cli.TranscendRAIDCliError as e:
            raise CallError(f'TranscendRAID {command}: {e}')
        job.set_progress(95, f'{description}: done')
        return report

    @private
    async def entry(self, name):
        state = await self.middleware.run_in_thread(cli.read_state, name)
        disks = await self.middleware.run_in_thread(membership.pool_disks, name, cli.retired_drive_ids(state))
        try:
            status, error = await self.run_tool('status', name), None
        except CallError as e:
            status, error = None, e.errmsg
        return cli.pool_entry(name, status, state, disks, error)

    @api_method(TranscendRAIDPoolQueryArgs, TranscendRAIDPoolQueryResult, roles=['POOL_READ'])
    async def query(self, filters, options):
        """
        Query TranscendRAID pools.

        Each entry carries TranscendRAID's capacity and health report; `details`
        holds the complete report, including per-drive survivability.
        """
        names = await self.middleware.run_in_thread(cli.pool_names)
        entries = [await self.entry(name) for name in names]
        return filter_list(entries, filters, options)

    @private
    async def get_instance(self, name):
        return await self.middleware.call('transcendraid.pool.query', [['name', '=', name]], {'get': True})

    @api_method(TranscendRAIDPoolPlanArgs, TranscendRAIDPoolPlanResult, roles=['POOL_READ'])
    async def plan(self, data):
        """
        Preview the zone layout and protected capacity for a set of drives.

        `disks` uses the capacities of attached disks; `sizes` adds hypothetical
        drives in bytes. Nothing is written to any disk.
        """
        verrors = ValidationErrors()
        sizes = list(data['sizes'])
        if data['disks']:
            known = {d['name']: d['size'] for d in await self.middleware.call('disk.query', [], {'select': ['name', 'size']})}
            for disk in data['disks']:
                if not known.get(disk):
                    verrors.add('transcendraid_pool_plan.disks', f'{disk}: disk not found or has no size')
                else:
                    sizes.append(known[disk])
        if len(sizes) < cli.MIN_DRIVES[data['redundancy']]:
            verrors.add(
                'transcendraid_pool_plan.sizes',
                f'{data["redundancy"]} needs at least {cli.MIN_DRIVES[data["redundancy"]]} drives',
            )
        verrors.check()
        return await self.run_tool('plan', options=[
            '--redundancy', cli.redundancy_arg(data['redundancy']), '--sizes', ','.join(str(s) for s in sizes),
        ])

    @private
    async def validate_name(self, schema, name, verrors):
        if not cli.POOL_NAME_RE.fullmatch(name):
            verrors.add(schema, 'Use 2 to 32 characters: a lowercase letter, then lowercase letters, digits, - or _')
            return
        if name in await self.middleware.run_in_thread(cli.pool_names):
            verrors.add(schema, 'A TranscendRAID pool with this name already exists')
        if name == await self.middleware.call('boot.pool_name'):
            verrors.add(schema, 'This name belongs to the boot pool')
        if await self.middleware.call('pool.query', [['name', '=', name]]):
            verrors.add(schema, 'A ZFS pool with this name already exists; both kinds mount under /mnt')
        mountpoint = cli.mountpoint_for(name)
        if await self.middleware.run_in_thread(os.path.ismount, mountpoint):
            verrors.add(schema, f'{mountpoint} is already a mount point')

    @private
    async def validate_new_disks(self, schema, disks, verrors):
        if len(set(disks)) != len(disks):
            verrors.add(schema, 'Each disk may be listed once')
            return
        availability = await self.middleware.call('disk.check_disks_availability', list(disks), False)
        for error in availability.errors:
            verrors.add(schema, error.errmsg, error.errno)

    @private
    async def start_timers(self, name):
        units = [template.format(name) for template in TIMER_TEMPLATES]
        proc = await run([SYSTEMCTL, 'enable', '--now', *units], check=False, encoding='utf-8', errors='replace')
        if proc.returncode != 0:
            self.logger.warning('TranscendRAID %s: enabling %s failed: %s', name, units, proc.stderr.strip())

    @api_method(
        TranscendRAIDPoolCreateArgs, TranscendRAIDPoolCreateResult, roles=['POOL_WRITE'],
        audit='TranscendRAID pool create', audit_extended=lambda data: data['name'],
    )
    @job(lock=_pool_lock)
    async def create(self, job, data):
        """
        Create a TranscendRAID pool from two or more disks of any sizes, mounted at /mnt/`name`.

        `SDR` survives one drive loss and needs two drives; `DDR` survives two and
        needs three. Capacity no partner drive can protect is reported as
        `unprotected` and kept out of the filesystem until a later drive covers it.
        """
        verrors = ValidationErrors()
        await self.validate_name('transcendraid_pool_create.name', data['name'], verrors)
        await self.validate_new_disks('transcendraid_pool_create.disks', data['disks'], verrors)
        if len(data['disks']) < cli.MIN_DRIVES[data['redundancy']]:
            verrors.add(
                'transcendraid_pool_create.disks',
                f'{data["redundancy"]} needs at least {cli.MIN_DRIVES[data["redundancy"]]} disks',
            )
        verrors.check()

        name = data['name']
        options = ['--mountpoint', cli.mountpoint_for(name), '--redundancy', cli.redundancy_arg(data['redundancy'])]
        if data['force_wipe']:
            options.append('--force-wipe')
        options += ['--devices', *[f'/dev/{disk}' for disk in data['disks']]]
        await self.run_operation(job, 'init', name, options, description=f'Creating TranscendRAID pool {name}')
        await self.start_timers(name)
        job.set_progress(100, f'Created TranscendRAID pool {name}')
        return await self.get_instance(name)

    @private
    async def require_pool(self, schema, name):
        if name not in await self.middleware.run_in_thread(cli.pool_names):
            verrors = ValidationErrors()
            verrors.add(schema, f'{name}: no such TranscendRAID pool')
            verrors.check()

    @api_method(
        TranscendRAIDPoolAddDiskArgs, TranscendRAIDPoolAddDiskResult, roles=['POOL_WRITE'],
        audit='TranscendRAID pool add disk', audit_extended=lambda name, data: f'{name}: {data["disk"]}',
    )
    @job(lock=_pool_lock)
    async def add_disk(self, job, name, data):
        """
        Add a disk of any size to a pool while it stays online.

        The new disk widens existing zones and can unlock capacity that was
        unprotected for lack of a partner drive.
        """
        await self.require_pool('transcendraid_pool_add_disk.name', name)
        verrors = ValidationErrors()
        await self.validate_new_disks('transcendraid_pool_add_disk.disk', [data['disk']], verrors)
        verrors.check()
        options = ['--device', f'/dev/{data["disk"]}']
        if data['force_wipe']:
            options.append('--force-wipe')
        await self.run_operation(job, 'add', name, options, description=f'Adding {data["disk"]} to {name}')
        job.set_progress(100, f'Added {data["disk"]} to {name}')
        return await self.get_instance(name)

    @api_method(
        TranscendRAIDPoolRemoveDiskArgs, TranscendRAIDPoolRemoveDiskResult, roles=['POOL_WRITE'],
        audit='TranscendRAID pool remove disk', audit_extended=lambda name, data: f'{name}: {data["drive"]}',
    )
    @job(lock=_pool_lock)
    async def remove_disk(self, job, name, data):
        """
        Evacuate a drive's data onto the other drives, then release it from the pool.

        Keep the drive attached until the job finishes. The pool must be healthy
        and have room for the evacuated data. An interrupted removal resumes when
        this call is repeated with the same drive.
        """
        await self.require_pool('transcendraid_pool_remove_disk.name', name)
        await self.run_operation(
            job, 'remove', name, ['--device', _drive_arg(data['drive'])],
            description=f'Removing {data["drive"]} from {name}',
        )
        job.set_progress(100, f'Removed {data["drive"]} from {name}')
        return await self.get_instance(name)

    @api_method(
        TranscendRAIDPoolReplaceDiskArgs, TranscendRAIDPoolReplaceDiskResult, roles=['POOL_WRITE'],
        audit='TranscendRAID pool replace disk',
        audit_extended=lambda name, data: f'{name}: {data["old"]} with {data["new"]}',
    )
    @job(lock=_pool_lock)
    async def replace_disk(self, job, name, data):
        """
        Replace an attached or failed drive with a new disk of sufficient size.
        """
        await self.require_pool('transcendraid_pool_replace_disk.name', name)
        verrors = ValidationErrors()
        await self.validate_new_disks('transcendraid_pool_replace_disk.new', [data['new']], verrors)
        verrors.check()
        options = ['--old', _drive_arg(data['old']), '--new', f'/dev/{data["new"]}']
        if data['force_wipe']:
            options.append('--force-wipe')
        await self.run_operation(
            job, 'replace', name, options, description=f'Replacing {data["old"]} with {data["new"]} in {name}',
        )
        job.set_progress(100, f'Replaced {data["old"]} with {data["new"]} in {name}')
        return await self.get_instance(name)

    @api_method(
        TranscendRAIDPoolSetRedundancyArgs, TranscendRAIDPoolSetRedundancyResult, roles=['POOL_WRITE'],
        audit='TranscendRAID pool set redundancy',
        audit_extended=lambda name, data: f'{name}: {data["redundancy"]}',
    )
    @job(lock=_pool_lock)
    async def set_redundancy(self, job, name, data):
        """
        Convert a pool online between single (`SDR`) and dual (`DDR`) redundancy.
        """
        await self.require_pool('transcendraid_pool_set_redundancy.name', name)
        await self.run_operation(
            job, 'set-redundancy', name, ['--redundancy', cli.redundancy_arg(data['redundancy'])],
            description=f'Converting {name} to {data["redundancy"]}',
        )
        job.set_progress(100, f'{name} uses {data["redundancy"]}')
        return await self.get_instance(name)

    @api_method(
        TranscendRAIDPoolAssembleArgs, TranscendRAIDPoolAssembleResult, roles=['POOL_WRITE'],
        audit='TranscendRAID pool assemble', audit_extended=lambda name, *_: name,
    )
    @job(lock=_pool_lock)
    async def assemble(self, job, name, options=None):
        """
        Assemble a pool's zone arrays from its saved state and mount it.
        """
        await self.require_pool('transcendraid_pool_assemble.name', name)
        state = await self.middleware.run_in_thread(cli.read_state, name)
        mountpoint = state['mountpoint'] if state else cli.mountpoint_for(name)
        args = ['--mountpoint', mountpoint]
        if isinstance(options, dict) and options.get('without_missing'):
            args.append('--without-missing')
        await self.run_operation(job, 'assemble', name, args, description=f'Assembling {name}')
        await self.start_timers(name)
        job.set_progress(100, f'Assembled {name}')
        return await self.get_instance(name)

    @api_method(
        TranscendRAIDPoolRelayoutArgs, TranscendRAIDPoolRelayoutResult, roles=['POOL_WRITE'],
        audit='TranscendRAID pool relayout', audit_extended=lambda name: name,
    )
    @job(lock=_pool_lock)
    async def relayout(self, job, name):
        """
        Split eligible zones to recover capacity stranded by mixed drive sizes.
        """
        await self.require_pool('transcendraid_pool_relayout.name', name)
        await self.run_operation(job, 'relayout', name, description=f'Re-laying out {name}')
        job.set_progress(100, f'Re-laid out {name}')
        return await self.get_instance(name)

    @private
    async def _shares_using_pool(self, mountpoint):
        prefix = mountpoint.rstrip('/')
        hits = []
        for label, method in (('SMB', 'sharing.smb.query'), ('NFS', 'sharing.nfs.query')):
            for share in await self.middleware.call(method):
                path = (share.get('path') or '').rstrip('/')
                if path == prefix or path.startswith(prefix + '/'):
                    hits.append(f'{label}: {path}')
        return hits

    @private
    async def stop_timers(self, name):
        units = [template.format(name) for template in TIMER_TEMPLATES]
        await run([SYSTEMCTL, 'disable', '--now', *units], check=False, encoding='utf-8', errors='replace')

    @api_method(
        TranscendRAIDPoolDestroyArgs, TranscendRAIDPoolDestroyResult, roles=['POOL_WRITE'],
        audit='TranscendRAID pool destroy', audit_extended=lambda name, *_: name,
    )
    @job(lock=_pool_lock)
    async def destroy(self, job, name, data):
        """
        Unmount a pool, stop its arrays, release verified partitions, and delete its saved state.
        """
        await self.require_pool('transcendraid_pool_destroy.name', name)
        verrors = ValidationErrors()
        if not data.get('confirm'):
            verrors.add('transcendraid_pool_destroy.confirm', 'Confirmation is required to destroy a pool')
        state = await self.middleware.run_in_thread(cli.read_state, name)
        mountpoint = state['mountpoint'] if state else cli.mountpoint_for(name)
        shares = await self._shares_using_pool(mountpoint)
        if shares:
            verrors.add('transcendraid_pool_destroy.name', f'Remove shares first: {", ".join(shares)}')
        verrors.check()
        # Stop the health check and scrub first so neither runs against a pool being destroyed,
        # and restart them if the engine refuses, so a pool that still exists stays monitored.
        await self.stop_timers(name)
        try:
            await self.run_operation(job, 'destroy', name, ['--yes'], description=f'Destroying {name}')
        except Exception:
            await self.start_timers(name)
            raise
        try:
            os.rmdir(mountpoint)
        except OSError:
            pass
        job.set_progress(100, f'Destroyed TranscendRAID pool {name}')
        return True

    @api_method(
        TranscendRAIDPoolReprotectArgs, TranscendRAIDPoolReprotectResult, roles=['POOL_WRITE'],
        audit='TranscendRAID pool reprotect', audit_extended=lambda name: name,
    )
    @job(lock=_pool_lock)
    async def reprotect(self, job, name):
        """
        Restore full protection after a drive loss by rebuilding degraded zones on the surviving drives.
        """
        await self.require_pool('transcendraid_pool_reprotect.name', name)
        report = await self.run_operation(job, 'reprotect', name, description=f'Re-protecting {name}')
        job.set_progress(100, f'Re-protected {name}')
        return report

    @api_method(
        TranscendRAIDPoolScrubArgs, TranscendRAIDPoolScrubResult, roles=['POOL_WRITE'],
        audit='TranscendRAID pool scrub', audit_extended=lambda name: name,
    )
    @job(lock=lambda args: f'transcendraid_scrub_{args[0] if args else ""}')
    async def scrub(self, job, name):
        """
        Verify every block's checksum with a Btrfs scrub.
        """
        await self.require_pool('transcendraid_pool_scrub.name', name)
        report = await self.run_operation(job, 'scrub', name, description=f'Scrubbing {name}')
        job.set_progress(100, f'Scrubbed {name}')
        return report

    @api_method(
        TranscendRAIDPoolMonitorArgs, TranscendRAIDPoolMonitorResult, roles=['POOL_WRITE'],
        audit='TranscendRAID pool monitor', audit_extended=lambda name: name,
    )
    @job(lock=_pool_lock)
    async def monitor(self, job, name):
        """
        Run TranscendRAID's health check now. A degraded pool is re-protected when the surviving drives have room.

        The report's `action` is `alert_only` when the pool needs attention that the check could not provide.
        """
        await self.require_pool('transcendraid_pool_monitor.name', name)
        report = await self.run_operation(job, 'monitor', name, alert_ok=True, description=f'Checking {name}')
        job.set_progress(100, f'Checked {name}')
        return report

    @private
    def get_disks(self):
        """Return {disk name: pool name} for every disk that serves a TranscendRAID pool."""
        try:
            names = cli.pool_names()
            retired = {name: cli.retired_drive_ids(cli.read_state(name)) for name in names}
            return membership.disks_by_pool(names, retired)
        except Exception:
            # Disk listings must keep working; report the fault and claim nothing.
            self.logger.error('TranscendRAID: failed to map pool disks', exc_info=True)
            return {}

    @private
    def names(self):
        """Return the names of all TranscendRAID pools, mounted or not."""
        return cli.pool_names()

    @private
    def share_names(self):
        """Return the names of mounted pools; shares may use paths under /mnt/<name>."""
        names = []
        for name in cli.pool_names():
            if os.path.ismount(cli.mountpoint_for(name)):
                names.append(name)
        return names

    @private
    async def assemble_all(self):
        """Assemble and mount every pool that is not mounted; log and skip any that fail."""
        results = {}
        for name in await self.middleware.run_in_thread(cli.pool_names):
            state = await self.middleware.run_in_thread(cli.read_state, name)
            mountpoint = state['mountpoint'] if state else cli.mountpoint_for(name)
            if await self.middleware.run_in_thread(os.path.ismount, mountpoint):
                results[name] = 'mounted'
                continue
            try:
                await self.run_tool('assemble', name, ['--mountpoint', mountpoint], timeout=ASSEMBLE_TIMEOUT_SEC)
            except CallError as e:
                self.logger.error('TranscendRAID %s: assembly failed: %s', name, e.errmsg)
                results[name] = f'failed: {e.errmsg}'
            else:
                self.logger.info('TranscendRAID %s: assembled and mounted at %s', name, mountpoint)
                results[name] = 'assembled'
        return results

    @private
    async def setup_on_boot(self):
        """Mount any pool the boot-time assembly unit left unmounted, then start its timers."""
        for name in await self.middleware.run_in_thread(cli.pool_names):
            state = await self.middleware.run_in_thread(cli.read_state, name)
            mountpoint = state['mountpoint'] if state else cli.mountpoint_for(name)
            if not await self.middleware.run_in_thread(os.path.ismount, mountpoint):
                assemble_job = await self.middleware.call('transcendraid.pool.assemble', name)
                await assemble_job.wait()
                if assemble_job.error:
                    self.logger.error('TranscendRAID %s: assembly failed: %s', name, assemble_job.error)
                    continue
            await self.start_timers(name)


async def _pool_post_import(middleware, pool):
    # pool.import_on_boot calls this hook with None once every ZFS pool is imported, before the
    # sharing hooks (order 0) regenerate their exports. Assembling here means shares on a
    # TranscendRAID pool find it mounted, without ordering any unit against middlewared.service.
    if pool is None:
        await middleware.call('transcendraid.pool.assemble_all')


async def _on_system_ready(middleware, event_type, args):
    middleware.create_task(middleware.call('transcendraid.pool.setup_on_boot'))


async def setup(middleware):
    middleware.register_hook('pool.post_import', _pool_post_import, order=-5000, sync=True)
    middleware.event_subscribe('system.ready', _on_system_ready)
    if await middleware.call('system.ready'):
        # The middleware restarted on a running system.
        middleware.create_task(middleware.call('transcendraid.pool.setup_on_boot'))
