# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
# Open base: TrueNAS middlewared c31d6a02df^, BSD-2-Clause.
# HA transition adaptation requires physical peer validation.

import asyncio
import os
import time
import contextlib
import threading
import logging
import errno
from collections import defaultdict

from middlewared.utils import filter_list
from middlewared.service import Service, job
from middlewared.service_exception import CallError
# from middlewared.plugins.failover_.zpool_cachefile import ZPOOL_CACHE_FILE
from middlewared.plugins.failover_.event_exceptions import AllZpoolsFailedToImport, IgnoreFailoverEvent, FencedError
from middlewared.plugins.failover_.scheduled_reboot_alert import WATCHDOG_ALERT_FILE
from middlewared.plugins.docker.state_utils import Status as DockerStatus
from middlewared.plugins.virt.utils import Status as VirtStatus
from middlewared.plugins.pwenc import PWENC_FILE_SECRET

logger = logging.getLogger('failover')
FAILOVER_LOCK_NAME = 'vrrp_event'


# When we get to the point of transitioning to MASTER or BACKUP
# we wrap the associated methods (`vrrp_master` and `vrrp_backup`)
# in a job (lock) so that we can protect the failover event.
#
# This does a few things:
#
#    1. protects us if we have an interface that has a
#        rapid succession of state changes
#
#    2. if we have a near simultaneous amount of
#        events get triggered for all interfaces
#        --this can happen on external network failure
#        --this happens when one node reboots
#        --this happens when keepalived service is restarted
#
# If any of the above scenarios occur, we want to ensure
# that only one thread is trying to run fenced or import the
# zpools.


class FailoverEventsService(Service):

    class Config:
        private = True
        namespace = 'failover.events'

    # represents if a failover event was successful or not
    FAILOVER_RESULT = None

    # list of critical services that get restarted first
    # before the other services during a failover event
    CRITICAL_SERVICES = ['iscsitarget', 'cifs', 'nfs', 'nvmet']
    BECOME_ACTIVE_SERVICES = ['iscsitarget', 'nvmet']

    # option to be given when changing the state of a service
    # during a failover event, we do not want to replicate
    # the state of a service to the other controller since
    # that's being handled by us explicitly
    HA_PROPAGATE = {'ha_propagate': False}

    # this is the time limit we place on exporting the
    # zpool(s) when becoming the BACKUP node
    ZPOOL_EXPORT_TIMEOUT = 4  # seconds

    async def restart_service(self, service, timeout):
        logger.info('Restarting %s', service)
        return await asyncio.wait_for(
            self.middleware.create_task(self.middleware.call('service.restart', service, self.HA_PROPAGATE)),
            timeout=timeout,
        )



    async def refresh_failover_status(self, jobid, event):
        # this is called in a background task so we need to make sure that
        # we wait on the current failover job to complete before we try
        # and update the failover status
        try:
            wait_id = await self.middleware.call('core.job_wait', jobid)
            await wait_id.wait(raise_error=True)
        except (CallError, KeyError):
            # `CallError` means the failover job didn't complete successfully
            # but we still want to refresh status in this scenario
            # `KeyError` shouldn't be possible but there exists a hypothetical
            # race condition...but we still want to refresh status
            pass
        except Exception:
            self.logger.error('Unhandled failover status exception', exc_info=True)
            return

        # update HA status on this controller
        await self.middleware.call('failover.status_refresh')
        if event == 'BACKUP':
            try:
                # we need to refresh status on the active node since webui subscribes
                # to failover.disabled.reasons which is responsible for showing the
                # various components on the dashboard as well as the HA status icon
                await self.middleware.call('failover.call_remote', 'failover.status_refresh')
            except Exception:
                self.logger.warning('Failed to refresh failover status on active node')

    def run_call(self, method, *args):
        try:
            return self.middleware.call_sync(method, *args)
        except IgnoreFailoverEvent:
            # `self.validate()` calls this method
            raise
        except Exception:
            raise

    def event(self, ifname, event):

        refresh, job = True, None
        try:
            job = self._event(ifname, event)
            return job
        except IgnoreFailoverEvent:
            refresh = False
        except Exception:
            self.logger.error('Unhandled exception processing failover event', exc_info=True)
        finally:
            # refreshing the failover status can cause delays in failover
            # there is no reason to refresh it if the event has been ignored
            if refresh and job is not None:
                self.middleware.create_task(self.refresh_failover_status(job.id, event))

    def _export_zpools(self, volumes):

        # export the zpool(s)
        try:
            for vol in volumes:
                if vol['status'] != 'OFFLINE':
                    self.middleware.call_sync('zfs.pool.export', vol['name'], {'force': True})
                    logger.info('Exported "%s"', vol['name'])
        except Exception as e:
            # catch any exception that could be raised
            # We sleep for 5 seconds here because this is
            # in its own thread. The calling thread waits
            # for self.ZPOOL_EXPORT_TIMEOUT and if this
            # thread is_alive(), then we violently reboot
            # the node
            logger.error('Error exporting "%s" with error %s', vol['name'], e)
            time.sleep(self.ZPOOL_EXPORT_TIMEOUT + 1)

    def generate_failover_data(self):

        # only care about name, guid, and status
        volumes = self.run_call(
            'pool.query', [], {
                'select': ['name', 'guid', 'status']
            }
        )

        failovercfg = self.run_call('failover.config')
        interfaces = self.run_call('interface.query')
        internal_ints = self.run_call('failover.internal_interfaces')

        data = {
            'disabled': failovercfg['disabled'],
            'master': failovercfg['master'],
            'timeout': failovercfg['timeout'],
            'groups': defaultdict(list),
            'volumes': volumes,
            'non_crit_interfaces': [
                i['id'] for i in filter_list(interfaces, [
                    ('failover_critical', '!=', True),
                ])
            ],
            'internal_interfaces': internal_ints,
        }

        for i in filter_list(interfaces, [('failover_critical', '=', True)]):
            data['groups'][i['failover_group']].append(i['id'])

        return data

    def validate(self, ifname, event):
        """
        When a failover event is generated we need to account for a few
        scenarios.

            1. if we are currently processing a failover event and then
                receive another event and the new event is a _different_
                event than the current one, we will wait for the current
                job to finish. Once that job is finished, we'll begin to
                process the next job that came in behind it. This is
                particularly important when an HA system is booted up for
                the first time (both controllers) OR if one controller is
                powered off and only one is powered on. In either of these
                scenarios, keepalived will send a BACKUP event and then 2
                seconds middlewared updates the config and reloads keepalived
                which sends another BACKUP event and then finally another 2
                seconds later, a MASTER event will be sent. In testing,
                the BACKUP event had not finished when we received the MASTER
                event so we ignored it therefore leaving the controller(s) in
                a busted state (both are BACKUP or the single controller would
                never promote itself)

            2. if we are currently processing a failover event and then
                receive another event and the new event is the _same_
                event as the current one, we log an informational message
                and raise an `IgnoreFailoverEvent` exception.
        """
        current_events = self.run_call(
            'core.get_jobs', [
                ('OR', [
                    ('method', '=', 'failover.events.vrrp_master'),
                    ('method', '=', 'failover.events.vrrp_backup')
                ]),
            ]
        )
        for i in current_events:
            cur_iface = i['arguments'][1]
            if i['state'] == 'RUNNING' and i['arguments'][2] == event:
                msg = f'Received {event!r} event for {ifname!r} but '
                msg += f'a duplicate event is currently running for {cur_iface!r}. Ignoring.'
                logger.info(msg)
                raise IgnoreFailoverEvent()

    def _event(self, ifname, event):

        # generate data to be used during the failover event
        fobj = self.generate_failover_data()

        if event != 'forcetakeover':
            if fobj['disabled'] and not fobj['master']:
                # if forcetakeover is false, and failover is disabled
                # and we're not set as the master controller, then
                # there is nothing we need to do.
                logger.warning('Failover is disabled but this node is marked as the BACKUP node. Assuming BACKUP.')
                raise IgnoreFailoverEvent()
            elif fobj['disabled']:
                raise IgnoreFailoverEvent()

            # If there is a state change on a non-critical interface then
            # ignore the event and return
            ignore = [i for i in fobj['non_crit_interfaces'] if i == ifname]
            if ignore:
                logger.warning('Ignoring state change on non-critical interface "%s".', ifname)
                raise IgnoreFailoverEvent()

            needs_imported = False
            for pool in self.run_call('pool.query', [('name', 'in', [i['name'] for i in fobj['volumes']])]):
                if pool['status'] == 'OFFLINE':
                    needs_imported = True
                    break

            # means all zpools are already imported
            if fobj['volumes'] and event == 'MASTER' and not needs_imported:
                logger.warning('Received a MASTER event but zpools are already imported, ignoring.')
                raise IgnoreFailoverEvent()

        # if we get here then the last verification step that
        # we need to do is ensure there aren't any current ongoing failover events
        self.run_call('failover.events.validate', ifname, event)

        # start the MASTER failover event
        if event in ('MASTER', 'forcetakeover'):
            return self.run_call('failover.events.vrrp_master', fobj, ifname, event)

        # start the BACKUP failover event
        elif event == 'BACKUP':
            return self.run_call('failover.events.vrrp_backup', fobj, ifname, event)






    async def become_active_service(self, service, timeout):
        return await asyncio.wait_for(
            self.middleware.create_task(self.middleware.call('service.become_active', service)),
            timeout=timeout,
        )

    async def restart_services(self, data):
        critical = data.get('critical', False)
        timeout = data.get('timeout', 15)
        rows = await self.middleware.call('datastore.query', 'services_services')
        services = [row['srv_service'] for row in rows if row['srv_enable']]
        services = [name for name in services if (name in self.CRITICAL_SERVICES) == critical]
        try:
            await self.middleware.call('dns.sync')
        except Exception:
            logger.exception('DNS synchronization failed during HA transition')
        tasks = [
            self.become_active_service(name, timeout) if name in self.BECOME_ACTIVE_SERVICES
            else self.restart_service(name, timeout)
            for name in services
        ]
        for name, result in zip(services, await asyncio.gather(*tasks, return_exceptions=True)):
            if isinstance(result, Exception):
                logger.error('Could not start %s during HA transition: %r', name, result)

    def fenced_start_loop(self, max_retries=4):
        result = 2
        for attempt in range(max_retries):
            result = self.run_call('failover.fenced.start')
            if result != 2:
                return result
            logger.warning('Peer retains disk reservations; attempt %d/%d', attempt + 1, max_retries)
        return result

    def iscsi_cleanup_alua_state(self):
        try:
            self.run_call('iscsi.scst.suspend', 30)
        except FileNotFoundError:
            return False, False
        except Exception:
            logger.exception('Could not suspend iSCSI before promotion')
            return False, False
        try:
            self.run_call('iscsi.alua.force_close_sessions')
            self.run_call('iscsi.alua.active_elected')
        except Exception:
            logger.exception('Could not clear prior standby ALUA state')
            return True, False
        return True, True

    def _attach_jbof(self, wait):
        try:
            task = self.run_call('jbof.configure_job', True) if wait else self.run_call('jbof.configure_job')
            if wait:
                for attempt in range(2):
                    try:
                        task.wait_sync(timeout=60)
                        break
                    except TimeoutError:
                        if attempt:
                            raise
                if task.error or task.result.get('failed'):
                    logger.error('JBOF attach failed: %r', task.error or task.result)
        except Exception:
            logger.exception('JBOF attach failed during HA transition')

    def _import_ha_pools(self, volumes, job):
        job.set_progress(None, description='IMPORTING')
        failures = []
        for pool in volumes:
            try:
                self.run_call('zfs.pool.import_pool', pool['guid'], {'altroot': '/mnt'}, True,
                              None, None, {'missing_log': True})
            except Exception as error:
                if getattr(error, 'errno', None) != errno.ENOENT:
                    failures.append((pool, error))
                    continue
                try:
                    self.run_call('zfs.pool.import_pool', pool['guid'], {'altroot': '/mnt'}, True,
                                  None, None, {'missing_log': True})
                except Exception as retry_error:
                    failures.append((pool, retry_error))
                    continue
            self.run_call('pool.handle_unencrypted_datasets_on_import', pool['name'])
            unlock = self.run_call('failover.unlock_zfs_datasets', pool['name'])
            unlock.wait_sync()
            if unlock.error or unlock.result['failed']:
                logger.error('Dataset unlock incomplete on %s: %r', pool['name'], unlock.error or unlock.result)
        for pool, error in failures:
            logger.error('Pool %s import failed: %r', pool['name'], error)
        if len(failures) == len(volumes):
            job.set_progress(None, description='ERROR')
            raise AllZpoolsFailedToImport()
        return len(failures)

    def quiesce_nvmet_for_backup(self):
        if not self.run_call('nvmet.global.running'):
            return
        if self.run_call('nvmet.global.ana_active') and self.run_call('failover.status') == 'BACKUP':
            try:
                self.run_call('etc.generate', 'nvmet')
                return
            except Exception:
                logger.exception('Could not render standby NVMe ANA state; stopping target')
        self.run_call('service.stop', 'nvmet', self.HA_PROPAGATE)

    @job(lock=FAILOVER_LOCK_NAME)
    def vrrp_master(self, job, fobj, ifname, event):
        job.set_progress(None, description='ELECTING')
        self._attach_jbof(wait=True)
        if event == 'forcetakeover':
            self.run_call('failover.fenced.stop')
            fence_result = self.run_call('failover.fenced.start', True)
        else:
            _, backups, _ = self.run_call('failover.vip.check_failover_group', ifname, fobj['groups'])
            if backups:
                job.set_progress(None, description='IGNORED')
                raise IgnoreFailoverEvent()
            self.run_call('failover.fenced.stop')
            fence_result = self.fenced_start_loop()
        if fence_result != 0:
            job.set_progress(None, description='ERROR')
            raise FencedError()

        self.run_call('vrrpthread.pause_events')
        try:
            self.run_call('service.reload', 'keepalived', self.HA_PROPAGATE)
        finally:
            self.run_call('vrrpthread.unpause_events')

        alua = bool(self.run_call('service.started_or_enabled', 'iscsitarget'))
        alua = alua and bool(self.run_call('iscsi.global.alua_enabled'))
        suspended, cleaned = self.iscsi_cleanup_alua_state() if alua else (False, False)
        if not fobj['volumes']:
            self.FAILOVER_RESULT = 'INFO'
            return self.FAILOVER_RESULT

        try:
            unlocked = self.run_call('disk.sed_unlock_all', True)
        except Exception:
            logger.exception('SED unlock failed during promotion')
            unlocked = False
        if unlocked:
            try:
                self.run_call('failover.call_remote', 'disk.retaste', [], {'raise_connect_error': False})
            except Exception:
                logger.exception('Peer disk retaste failed')

        self._import_ha_pools(fobj['volumes'], job)
        if alua and cleaned:
            self.run_call('iscsi.alua.activate_extents')
        self.run_call('failover.status_refresh')
        self.run_call('etc.generate', 'rc')
        self.run_call('systemdataset.setup')
        self.run_call('failover.events.restart_services', {'critical': True})
        self.run_call('directoryservices.setup')
        self.middleware.create_task(self.middleware.call('zfs.pool.ddt_prefetch_pools'))
        firewall = self.run_call('failover.firewall.accept_all')
        firewall.wait_sync()
        if firewall.error:
            logger.error('Unable to open HA firewall: %r', firewall.error)
        self.run_call('etc.generate', 'cron')
        self.run_call('disk.sync_all', {'zfs_guid': True})
        if alua:
            try:
                if suspended:
                    self.run_call('iscsi.scst.clear_suspend')
                self.run_call('iscsi.alua.reset_active')
            except Exception:
                logger.exception('ALUA active-state completion failed')
        self.run_call('failover.events.restart_services', {'critical': False, 'timeout': 60})
        self.run_call('service.restart', 'netdata')
        self.run_call('zettarepl.update_tasks')
        self.run_call('alert.block_failover_alerts')
        self.run_call('alert.initialize', False)
        self.run_call('truecommand.start_truecommand_service')
        self.run_call('failover.reboot.discard_unbound_remote_reboot_reasons')
        if (config := self.run_call('kmip.config')) and config['enabled']:
            self.run_call('kmip.initialize_keys')
        self.start_apps()
        self.start_virt()
        self.run_call('interface.persist_link_addresses')
        try:
            self.run_call('failover.reboot.info')
        except Exception:
            logger.warning('Peer reboot state refresh failed', exc_info=True)
        job.set_progress(None, description='SUCCESS')
        self.FAILOVER_RESULT = 'SUCCESS'
        return self.FAILOVER_RESULT

    @job(lock=FAILOVER_LOCK_NAME)
    def vrrp_backup(self, job, fobj, ifname, event):
        masters, _, _ = self.run_call('failover.vip.check_failover_group', ifname, fobj['groups'])
        if masters:
            job.set_progress(None, description='IGNORED')
            raise IgnoreFailoverEvent()

        for name, target in (('docker', self.stop_apps), ('virt', self.stop_virt)):
            threading.Thread(target=target, name=f'ha_stop_{name}').start()
        self.run_call('service.stop', 'netdata', self.HA_PROPAGATE)
        firewall = self.run_call('failover.firewall.drop_all')
        firewall.wait_sync()
        if firewall.error:
            logger.error('Unable to close HA firewall: %r', firewall.error)
        self.run_call('vrrpthread.pause_events')
        self.run_call('service.stop', 'keepalived', self.HA_PROPAGATE)
        self.quiesce_nvmet_for_backup()

        try:
            with open(WATCHDOG_ALERT_FILE, 'w') as handle:
                handle.write(str(time.time()))
                handle.flush()
                os.fsync(handle.fileno())
        except OSError:
            logger.exception('Unable to write HA watchdog marker')
        export = threading.Thread(target=self._export_zpools, args=(fobj['volumes'],),
                                  name='ha_export_pools')
        export.start()
        export.join(timeout=self.ZPOOL_EXPORT_TIMEOUT)
        if export.is_alive():
            with open('/proc/sys/kernel/sysrq', 'w') as handle:
                handle.write('1')
            with open('/proc/sysrq-trigger', 'w') as handle:
                handle.write('b')
            raise RuntimeError('Pool export exceeded watchdog limit')

        self.run_call('failover.fenced.stop')
        try:
            self.run_call('failover.call_remote', 'failover.send_small_file', [PWENC_FILE_SECRET],
                          {'raise_connect_error': False})
        except Exception:
            logger.exception('Could not sync peer encryption seed')
        self._attach_jbof(wait=False)
        with contextlib.suppress(OSError):
            os.unlink(WATCHDOG_ALERT_FILE)
        self.run_call('failover.status_refresh')
        self.run_call('systemdataset.setup')
        self.run_call('etc.generate', 'cron')
        self.run_call('truecommand.stop_truecommand_service')
        self.run_call('service.stop', 'mountd')
        if self.run_call('datastore.query', 'services.services', [['srv_service', '=', 'ssh']],
                         {'get': True})['srv_enable']:
            self.run_call('service.restart', 'ssh', self.HA_PROPAGATE)
        if self.run_call('iscsi.global.alua_enabled') and self.run_call('service.started_or_enabled', 'iscsitarget'):
            self.run_call('iscsi.alua.standby_write_empty_config', True)
            self.run_call('etc.generate', 'scst')
            action = 'restart' if self.run_call('iscsi.scst.is_kernel_module_loaded') else 'start'
            self.run_call(f'service.{action}', 'iscsitarget', self.HA_PROPAGATE)
        for method, arguments in (
            ('failover.sync_keys_to_remote_node', []), ('interface.persist_link_addresses', []),
        ):
            try:
                self.run_call('failover.call_remote', method, arguments, {'raise_connect_error': False})
            except Exception:
                logger.exception('Peer update failed: %s', method)
        self.run_call('service.start', 'keepalived', self.HA_PROPAGATE)
        self.run_call('vrrpthread.unpause_events')
        self.run_call('disk.retaste')
        self.FAILOVER_RESULT = 'SUCCESS'
        return self.FAILOVER_RESULT

    def start_apps(self):
        self.start_apps_impl()

    def start_apps_impl(self):
        pool = self.run_call('docker.config')['pool']
        if not pool:
            self.middleware.call_sync('docker.state.set_status', DockerStatus.UNCONFIGURED.value)
            return
        try:
            self.run_call('docker.state.start_service', True)
        except Exception:
            logger.exception('Docker start failed after HA promotion')

    def stop_apps(self):
        if self.run_call('docker.config')['dataset']:
            try:
                self.run_call('service.stop', 'docker')
            except Exception:
                logger.exception('Docker stop failed before HA demotion')

    def start_virt(self):
        task = self.run_call('virt.global.setup')
        task.wait_sync(timeout=10)
        if task.error:
            logger.error('Virt setup failed: %r', task.error)
        else:
            state = self.run_call('virt.global.config')['state']
            if state not in (VirtStatus.INITIALIZED.value, VirtStatus.NO_POOL.value):
                logger.warning('Virt entered state %r after promotion', state)

    def stop_virt(self):
        task = self.run_call('virt.global.reset')
        task.wait_sync(timeout=15)
        if task.error:
            logger.error('Virt reset failed: %r', task.error)

async def vrrp_fifo_hook(middleware, data):
    ifname = data['ifname']
    event = data['event']
    middleware.send_event(
        'failover.vrrp_event',
        'CHANGED',
        fields={
            'ifname': ifname,
            'event': event,
        }
    )

    await middleware.call('failover.events.event', ifname, event)


def setup(middleware):
    middleware.event_register('failover.vrrp_event', 'Sent when a VRRP state changes.')
    middleware.register_hook('vrrp.fifo', vrrp_fifo_hook)
