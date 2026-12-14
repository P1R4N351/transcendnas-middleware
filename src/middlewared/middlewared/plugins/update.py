# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
from middlewared.schema import accepts, Bool, Dict, Str
from middlewared.service import job, private, CallError, Service, pass_app
import middlewared.sqlalchemy as sa
from middlewared.plugins.update_.utils import UPLOAD_LOCATION, scale_update_server
from middlewared.plugins.update_.profiles import PROFILES, profile_allows

import enum
import errno
import os
import shutil
import subprocess
import textwrap
import pathlib
import re

SYSTEM_UPGRADE_REBOOT_REASON = 'System upgrade'


def parse_train_name(name):
    parts = name.split('-')
    if len(parts) >= 3 and parts[0].lower() == 'genasis':
        return [parts[1], '-'.join(parts[2:])]
    if len(parts) >= 4 and parts[0] == 'TrueNAS' and parts[1] == 'SCALE':
        # Existing installations can still carry the legacy four-part train.
        return [parts[2], '-'.join(parts[3:])]
    raise ValueError(f'Invalid update train: {name!r}')


class CompareTrainsResult(enum.Enum):
    MAJOR_DOWNGRADE = "MAJOR_DOWNGRADE"
    MAJOR_UPGRADE = "MAJOR_UPGRADE"
    NIGHTLY_DOWNGRADE = "NIGHTLY_DOWNGRADE"
    NIGHTLY_UPGRADE = "NIGHTLY_UPGRADE"


BAD_UPGRADES = {
    CompareTrainsResult.NIGHTLY_DOWNGRADE: textwrap.dedent("""\
        You're not allowed to change away from the nightly train, it is considered a downgrade.
        If you have an existing boot environment that uses that train, boot into it in order to upgrade
        that train.
    """),
    CompareTrainsResult.MAJOR_DOWNGRADE: textwrap.dedent("""\
        Downgrading a geNASis installation is not supported.
        If you have an existing boot environment that uses that train, boot into it in order to upgrade
        that train.
    """),
}


def compare_trains(t1, t2):
    if (t1.split('-', 1)[0].lower() == 'genasis') != (t2.split('-', 1)[0].lower() == 'genasis'):
        raise ValueError('Online update trains cannot cross product families')

    v1 = parse_train_name(t1)
    v2 = parse_train_name(t2)

    branch1 = v1[1].lower()
    branch2 = v2[1].lower()
    if branch1 != branch2:
        if branch2 == "nightlies":
            return CompareTrainsResult.NIGHTLY_UPGRADE
        elif branch1 == "nightlies":
            return CompareTrainsResult.NIGHTLY_DOWNGRADE

    if v1[0] != v2[0]:
        if tuple(map(int, v1[0].split('.'))) > tuple(map(int, v2[0].split('.'))):
            return CompareTrainsResult.MAJOR_DOWNGRADE
        else:
            return CompareTrainsResult.MAJOR_UPGRADE


def auto_update_trains(trains_data, profile):
    """Consider newer trains through the next stable train, then the current train."""
    current = trains_data['current_train']
    raw_trains = trains_data['trains']
    valid_train = re.compile(r'genasis-[0-9]+\.[0-9]+-[A-Za-z0-9_-]+').fullmatch
    if not valid_train(current) or current not in raw_trains:
        # A feed missing the installed train cannot establish a safe stable boundary.
        return []

    def order(name):
        version, channel = parse_train_name(name)
        return tuple(map(int, version.split('.'))), raw_trains[name].get('stable', True), channel

    candidates = []
    for name, metadata in raw_trains.items():
        if not valid_train(name) or not isinstance(metadata, dict):
            continue
        try:
            relation = compare_trains(current, name)
            order(name)
        except (ValueError, TypeError):
            continue
        if relation not in BAD_UPGRADES:
            candidates.append(name)

    candidates.sort(key=order)
    if current not in candidates:
        return []
    future = []
    for name in candidates[candidates.index(current) + 1:]:
        metadata = raw_trains[name]
        if name not in trains_data['trains_redirection'] and profile_allows(metadata.get('profile'), profile):
            future.append(name)
        if metadata.get('stable', True):
            break
    future.reverse()
    if profile_allows(raw_trains[current].get('profile'), profile):
        future.append(current)
    return future


class UpdateModel(sa.Model):
    __tablename__ = 'system_update'

    id = sa.Column(sa.Integer(), primary_key=True)
    upd_autocheck = sa.Column(sa.Boolean(), default=True)
    upd_train = sa.Column(sa.String(50))
    upd_profile = sa.Column(sa.String(20), default='GENERAL')


class UpdateService(Service):

    class Config:
        cli_namespace = 'system.update'

    @accepts(roles=['SYSTEM_UPDATE_READ'])
    async def get_auto_download(self):
        """
        Returns if update auto-download is enabled.
        """
        return (await self.middleware.call('datastore.config', 'system.update'))['upd_autocheck']

    @accepts(Bool('autocheck'), roles=['SYSTEM_UPDATE_WRITE'])
    async def set_auto_download(self, autocheck):
        """
        Sets if update auto-download is enabled.
        """
        config = await self.middleware.call('datastore.config', 'system.update')
        await self.middleware.call('datastore.update', 'system.update', config['id'], {'upd_autocheck': autocheck})
        await self.middleware.call('service.restart', 'cron')

    @accepts(roles=['SYSTEM_UPDATE_READ'])
    async def get_profile(self):
        return (await self.middleware.call('datastore.config', 'system.update'))['upd_profile']

    @accepts(roles=['SYSTEM_UPDATE_READ'])
    async def current_version_profile(self):
        manifest = await self.middleware.call('update.get_manifest_file')
        if manifest.get('profile') in PROFILES:
            return manifest['profile']
        # Older images have no profile tag; their release channel is the available local evidence.
        version = manifest.get('version', '').upper()
        if any(channel in version for channel in ('MASTER', 'NIGHTLY', 'INTERNAL')):
            return 'DEVELOPER'
        return 'GENERAL'

    @accepts(roles=['SYSTEM_UPDATE_READ'])
    def profile_choices(self):
        return {key: {'name': value[0], 'description': value[1]} for key, value in PROFILES.items()}

    @accepts(Str('profile', enum=list(PROFILES)), roles=['SYSTEM_UPDATE_WRITE'])
    async def set_profile(self, profile):
        config = await self.middleware.call('datastore.config', 'system.update')
        if config['upd_profile'] != profile:
            await self.middleware.call('datastore.update', 'system.update', config['id'], {'upd_profile': profile})
        return True

    @accepts(roles=['SYSTEM_UPDATE_READ'])
    def get_trains(self):
        """
        Returns available trains dict and the currently configured train as well as the
        train of currently booted environment.
        """

        has_feed = bool(scale_update_server())
        if has_feed:
            self.middleware.call_sync('network.general.will_perform_activity', 'update')

        data = self.middleware.call_sync('datastore.config', 'system.update')

        trains_data = self.middleware.call_sync('update.get_trains_data')
        current_train = trains_data['current_train']
        trains = trains_data['trains']
        selected = None
        for name, train in list(trains.items()):
            try:
                result = compare_trains(current_train, name)
            except ValueError:
                self.logger.warning(
                    "Failed to compare trains %r and %r", current_train, name, exc_info=True
                )
                trains.pop(name)
                continue
            else:
                if result in BAD_UPGRADES:
                    trains.pop(name)
                    continue

            if has_feed and not profile_allows(
                train.get('profile') if isinstance(train, dict) else None, data['upd_profile']
            ):
                trains.pop(name)
                continue

            if not selected and data['upd_train'] == name:
                selected = data['upd_train']
            if name in trains_data['trains_redirection']:
                trains.pop(name)
                continue
        if selected in trains_data['trains_redirection']:
            selected = trains_data['trains_redirection'][selected]
        if not trains:
            trains[current_train] = {'description': 'geNASis: manual update files'}
        if selected not in trains:
            selected = current_train if current_train in trains else next(iter(trains))
        return {
            'trains': trains,
            'current': current_train,
            'selected': selected,
        }

    @private
    def get_auto_update(self):
        if not scale_update_server():
            return self.middleware.call_sync('update.check_train', self.get_trains()['selected'])
        self.middleware.call_sync('network.general.will_perform_activity', 'update')
        data = self.middleware.call_sync('datastore.config', 'system.update')
        trains_data = self.middleware.call_sync('update.get_trains_data')
        for train in auto_update_trains(trains_data, data['upd_profile']):
            result = self.middleware.call_sync('update.check_train', train)
            if result['status'] == 'AVAILABLE':
                return result
        return {'status': 'UNAVAILABLE'}

    @accepts(Str('train', empty=False), roles=['SYSTEM_UPDATE_WRITE'])
    def set_train(self, train):
        """
        Set an update train to be used by default in updates.
        """
        return self.__set_train(train)

    def __set_train(self, train, trains=None):
        """
        Wrapper so we don't call get_trains twice on update method.
        """
        if trains is None:
            trains = self.get_trains()
        data = self.middleware.call_sync('datastore.config', 'system.update')
        if scale_update_server() and not profile_allows(
            trains['trains'].get(train, {}).get('profile'), data['upd_profile']
        ):
            raise CallError('Train does not match the selected update profile.', errno.EINVAL)
        if train != trains['selected']:
            if train not in trains['trains']:
                raise CallError('Invalid train name.', errno.ENOENT)

            try:
                result = compare_trains(trains['current'], train)
            except ValueError as e:
                self.logger.warning(
                    "Failed to compare trains %r and %r", trains['current'], train, exc_info=True
                )
                raise CallError('Invalid train name.', errno.EINVAL) from e
            else:
                if result in BAD_UPGRADES:
                    raise CallError(BAD_UPGRADES[result])

            if data['upd_train'] != train:
                self.middleware.call_sync('datastore.update', 'system.update', data['id'], {
                    'upd_train': train
                })

        return True

    @accepts(Dict(
        'update-check-available',
        Str('train', required=False),
        required=False,
    ), roles=['SYSTEM_UPDATE_READ'])
    def check_available(self, attrs):
        """
        Checks if there is an update available from update server.

        status:
          - REBOOT_REQUIRED: an update has already been applied
          - AVAILABLE: an update is available
          - UNAVAILABLE: no update available
          - HA_UNAVAILABLE: HA is non-functional

        .. examples(websocket)::

          Check available update using default train:

            :::javascript
            {
                "id": "6841f242-840a-11e6-a437-00e04d680384",
                "msg": "method",
                "method": "update.check_available"
            }
        """

        try:
            applied = self.middleware.call_sync('cache.get', 'update.applied')
        except KeyError:
            applied = False
        if applied is True:
            return {'status': 'REBOOT_REQUIRED'}

        if self.middleware.call_sync('failover.licensed'):

            # First, let's make sure HA is functional
            if self.middleware.call_sync('failover.disabled.reasons'):
                return {'status': 'HA_UNAVAILABLE'}

            # If its HA and standby is running old version we assume
            # legacy upgrade and check update on standby.
            try:
                self.middleware.call_sync(
                    'failover.call_remote', 'failover.upgrade_version',
                )
            except CallError as e:
                if e.errno != CallError.ENOMETHOD:
                    raise
                return self.middleware.call_sync(
                    'failover.call_remote', 'update.check_available', [attrs],
                )

        trains = self.middleware.call_sync('update.get_trains')
        train = (attrs or {}).get('train')
        if not train:
            return self.middleware.call_sync('update.get_auto_update')
        elif train not in trains['trains']:
            raise CallError('Invalid train name.', errno.ENOENT)

        return self.middleware.call_sync('update.check_train', train)

    @accepts(Str('path', null=True, default=None), roles=['SYSTEM_UPDATE_READ'])
    async def get_pending(self, path):
        """
        Gets a list of packages already downloaded and ready to be applied.
        Each entry of the lists consists of type of operation and name of it, e.g.

          {
            "operation": "upgrade",
            "name": "baseos-11.0 -> baseos-11.1"
          }
        """
        if path is None:
            path = await self.middleware.call('update.get_update_location')

        return await self.middleware.call('update.get_pending_in_path', path)

    @accepts(Dict(
        'update',
        Str('dataset_name', null=True, default=None),
        Bool('resume', default=False),
        Str('train', null=True, default=None),
        Bool('reboot', default=False),
    ), roles=['SYSTEM_UPDATE_WRITE'])
    @job(lock='update')
    @pass_app(rest=True)
    async def update(self, app, job, attrs):
        """
        Downloads (if not already in cache) and apply an update.

        `resume` should be set to `true` if a previous call to this method returned a `CallError` with `errno=EAGAIN`
        meaning that an upgrade can be performed with a warning and that warning is accepted. In that case, update
        process will be continued using an already downloaded file without performing any extra checks.
        """
        location = await self.middleware.call('update.get_update_location')

        if attrs['resume']:
            options = {'raise_warnings': False}
        else:
            options = {}

            trains = await self.middleware.call('update.get_trains')

            if attrs['train']:
                await self.middleware.run_in_thread(self.__set_train, attrs['train'], trains)
                train = attrs['train']
            else:
                available = await self.middleware.call('update.get_auto_update')
                if available['status'] != 'AVAILABLE':
                    raise CallError('No update available')
                train = available['train']

            update = await self.middleware.call('update.download_update', job, train, location, 50)
            if not update:
                raise CallError('No update available')

        await self.middleware.call('update.install', job, os.path.join(location, 'update.sqsh'), options)
        await self.middleware.call('cache.put', 'update.applied', True)
        await self.middleware.call_hook('update.post_update')

        if attrs['reboot']:
            await self.middleware.call('system.reboot', SYSTEM_UPGRADE_REBOOT_REASON, {'delay': 10}, app=app)

        return True

    @accepts(roles=['SYSTEM_UPDATE_WRITE'])
    @job(lock='updatedownload')
    def download(self, job):
        """
        Download the newest eligible update through the next stable train.
        """
        available = self.middleware.call_sync('update.get_auto_update')
        if available['status'] != 'AVAILABLE':
            return False
        train = available['train']
        location = self.middleware.call_sync('update.get_update_location')

        return self.middleware.call_sync('update.download_update', job, train, location, 100)

    @private
    async def download_update(self, *args):
        await self.middleware.call('network.general.will_perform_activity', 'update')
        return await self.middleware.call('update.download_impl', *args)

    @accepts(
        Str('path'),
        Dict(
            'options',
            Str('dataset_name', null=True, default=None),
            Bool('resume', default=False),
            Bool('cleanup', default=True),
        ),
        roles=['SYSTEM_UPDATE_WRITE']
    )
    @job(lock='update')
    def manual(self, job, path, options):
        """
        Update the system using a manual update file.

        `path` must be the absolute path to the update file.

        `options.resume` should be set to `true` if a previous call to this method returned a `CallError` with
        `errno=EAGAIN` meaning that an upgrade can be performed with a warning and that warning is accepted.

        If `options.cleanup` is set to `false` then the manual update file won't be removed on update success and
        newly created BE won't be removed on update failure (useful for debugging purposes).
        """
        if options.pop('resume'):
            options['raise_warnings'] = False

        update_file = pathlib.Path(path)

        # make sure absolute path was given
        if not update_file.is_absolute():
            raise CallError('Absolute path must be provided.', errno.ENOENT)

        # make sure file exists
        if not update_file.exists():
            raise CallError('File does not exist.', errno.ENOENT)

        unlink_file = True
        try:
            try:
                self.middleware.call_sync(
                    'update.install', job, str(update_file.absolute()), options,
                )
            except Exception as e:
                if isinstance(e, CallError):
                    if e.errno == errno.EAGAIN:
                        unlink_file = False

                    raise
                else:
                    self.logger.debug('Applying manual update failed', exc_info=True)
                    raise CallError(str(e), errno.EFAULT)

            job.set_progress(95, 'Cleaning up')
        finally:
            if options['cleanup']:
                if unlink_file:
                    if os.path.exists(path):
                        os.unlink(path)

        if path.startswith(UPLOAD_LOCATION):
            self.middleware.call_sync('update.destroy_upload_location')

        self.middleware.call_hook_sync('update.post_update')

    @private
    def file_impl(self, job, options):
        if options['resume']:
            update_options = {'raise_warnings': False}
        else:
            update_options = {}

        dest = options['destination']
        if not dest:
            if not options['resume']:
                try:
                    self.middleware.call_sync('update.create_upload_location')
                except Exception as e:
                    raise CallError(str(e))
            dest = UPLOAD_LOCATION
        elif not dest.startswith('/mnt/'):
            raise CallError(f'Destination: {dest!r} must reside within a pool')

        if not os.path.isdir(dest):
            raise CallError(f'Destination: {dest!r} is not a directory')

        destfile = os.path.join(dest, 'manualupdate.sqsh')

        unlink_destfile = True
        try:
            if options['resume']:
                if not os.path.exists(destfile):
                    raise CallError('There is no uploaded file to resume')
            else:
                job.check_pipe('input')
                job.set_progress(10, 'Writing uploaded file to disk')
                with open(destfile, 'wb') as f:
                    shutil.copyfileobj(job.pipes.input.r, f, 1048576)

            try:
                self.middleware.call_sync('update.install', job, destfile, update_options)
            except CallError as e:
                if e.errno == errno.EAGAIN:
                    unlink_destfile = False
                raise
            job.set_progress(95, 'Cleaning up')
        finally:
            if unlink_destfile:
                if os.path.exists(destfile):
                    os.unlink(destfile)

        if dest == UPLOAD_LOCATION:
            self.middleware.call_sync('update.destroy_upload_location')

    @accepts(Dict(
        'updatefile',
        Bool('resume', default=False),
        Str('destination', null=True, default=None),
    ), roles=['SYSTEM_UPDATE_WRITE'])
    @job(lock='update')
    async def file(self, job, options):
        """
        Updates the system using the uploaded .tar file.

        `resume` should be set to `true` if a previous call to this method returned a `CallError` with `errno=EAGAIN`
        meaning that an upgrade can be performed with a warning and that warning is accepted. In that case, re-uploading
        the file is not necessary.

        Use null `destination` to create a temporary location.
        """
        await self.middleware.run_in_thread(self.file_impl, job, options)
        await self.middleware.call_hook('update.post_update')
        job.set_progress(100, 'Update completed')

    @private
    async def get_update_location(self):
        syspath = (await self.middleware.call('systemdataset.config'))['path']
        if syspath:
            path = f'{syspath}/update'
        else:
            path = UPLOAD_LOCATION
        os.makedirs(path, exist_ok=True)
        return path


async def setup(middleware):
    await middleware.call('network.general.register_activity', 'update', 'Update')
