# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import base64
import binascii
import zlib

import middlewared.sqlalchemy as sa
from middlewared.api import api_method
from middlewared.api.current import (NVMetHostCreateArgs,
                                     NVMetHostCreateResult,
                                     NVMetHostDeleteArgs,
                                     NVMetHostDeleteResult,
                                     NVMetHostDhchapDhgroupChoicesArgs,
                                     NVMetHostDhchapDhgroupChoicesResult,
                                     NVMetHostDhchapHashChoicesArgs,
                                     NVMetHostDhchapHashChoicesResult,
                                     NVMetHostEntry,
                                     NVMetHostGenerateKeyArgs,
                                     NVMetHostGenerateKeyResult,
                                     NVMetHostUpdateArgs,
                                     NVMetHostUpdateResult)
from middlewared.service import CRUDService, ValidationErrors, private
from middlewared.service_exception import CallError
from middlewared.utils import run
from .constants import DHCHAP_DHGROUP, DHCHAP_HASH


def validate_dhchap_key(key):
    parts = key.split(':')
    if len(parts) != 4 or parts[0] != 'DHHC-1' or parts[3] or parts[1] not in ('00', '01', '02', '03'):
        raise ValueError('Invalid DH-CHAP key format')

    try:
        decoded = base64.b64decode(parts[2], validate=True)
    except (binascii.Error, ValueError) as e:
        raise ValueError('Invalid DH-CHAP key encoding') from e

    secret_length = len(decoded) - 4
    expected = {'00': (32, 48, 64), '01': (32,), '02': (48,), '03': (64,)}[parts[1]]
    if secret_length not in expected:
        raise ValueError('Invalid DH-CHAP secret length')
    if int.from_bytes(decoded[-4:], 'little') != zlib.crc32(decoded[:-4]):
        raise ValueError('Invalid DH-CHAP key checksum')


class NVMetHostModel(sa.Model):
    __tablename__ = 'services_nvmet_host'

    id = sa.Column(sa.Integer(), primary_key=True)
    nvmet_host_hostnqn = sa.Column(sa.String(255), unique=True)
    nvmet_host_dhchap_key = sa.Column(sa.EncryptedText(), nullable=True)
    nvmet_host_dhchap_ctrl_key = sa.Column(sa.EncryptedText(), nullable=True)
    nvmet_host_dhchap_dhgroup = sa.Column(sa.Integer(), default=0)
    nvmet_host_dhchap_hash = sa.Column(sa.Integer(), default=0)


class NVMetHostService(CRUDService):

    class Config:
        namespace = 'nvmet.host'
        datastore = 'services.nvmet_host'
        datastore_prefix = 'nvmet_host_'
        datastore_extend = 'nvmet.host.extend'
        cli_private = True
        role_prefix = 'SHARING_NVME_TARGET'
        entry = NVMetHostEntry

    @api_method(
        NVMetHostCreateArgs,
        NVMetHostCreateResult,
        audit='Create NVMe target host',
        audit_extended=lambda data: data['hostnqn']
    )
    async def do_create(self, data):
        """
        Create an NVMe target `host`.

        This may be then be associated with one or more `subsystems` to control access.
        """
        verrors = ValidationErrors()
        await self.__validate(verrors, data, 'nvmet_host_create')
        verrors.check()

        await self.compress(data)
        data['id'] = await self.middleware.call(
            'datastore.insert', self._config.datastore, data,
            {'prefix': self._config.datastore_prefix})

        await self.middleware.call('nvmet.global.reload')
        return await self.get_instance(data['id'])

    @api_method(
        NVMetHostUpdateArgs,
        NVMetHostUpdateResult,
        audit='Update NVMe target host',
        audit_callback=True
    )
    async def do_update(self, audit_callback, id_, data):
        """
        Update NVMe target `host` of `id`.
        """
        old = await self.get_instance(id_)
        audit_callback(old['hostnqn'])
        new = old.copy()
        new.update(data)

        verrors = ValidationErrors()
        await self.__validate(verrors, new, 'nvmet_host_update', old=old)
        verrors.check()

        await self.compress(new)
        await self.middleware.call(
            'datastore.update', self._config.datastore, id_, new,
            {'prefix': self._config.datastore_prefix}
        )

        await self.middleware.call('nvmet.global.reload')
        return await self.get_instance(id_)

    @api_method(
        NVMetHostDeleteArgs,
        NVMetHostDeleteResult,
        audit='Delete NVMe target host',
        audit_callback=True
    )
    async def do_delete(self, audit_callback, id_, options):
        """
        Delete NVMe target `host` of `id`.
        """
        force = options.get('force', False)
        verrors = ValidationErrors()
        host = await self.get_instance(id_)
        audit_callback(host['hostnqn'])

        host_subsys_ids = {x['id']: x['subsys']['name'] for x in
                           await self.middleware.call('nvmet.host_subsys.query', [['host.id', '=', id_]])}
        if host_subsys_ids and not force:
            count = len(host_subsys_ids)
            if count == 1:
                name = list(host_subsys_ids.values())[0]
                verrors.add('nvmet_host_delete.id',
                            f'Host {host["hostnqn"]} used by 1 subsystem: {name}')
            else:
                names = list(host_subsys_ids.values())[:3]
                postfix = ",..." if count > 3 else ""
                verrors.add('nvmet_host_delete.id',
                            f'Host {host["hostnqn"]} used by {count} subsystems: {",".join(names)}{postfix}')
        verrors.check()

        # The association foreign key cascades in the same database statement.
        rv = await self.middleware.call('datastore.delete', self._config.datastore, id_)
        await self.middleware.call('nvmet.global.reload')
        return rv

    @private
    async def extend(self, data):
        data['dhchap_dhgroup'] = DHCHAP_DHGROUP.by_db(data['dhchap_dhgroup']).api
        data['dhchap_hash'] = DHCHAP_HASH.by_db(data['dhchap_hash']).api
        return data

    @private
    async def compress(self, data):
        if 'dhchap_dhgroup' in data:
            data['dhchap_dhgroup'] = DHCHAP_DHGROUP.by_api(data['dhchap_dhgroup']).db
        if 'dhchap_hash' in data:
            data['dhchap_hash'] = DHCHAP_HASH.by_api(data['dhchap_hash']).db
        return data

    async def __validate(self, verrors, data, schema_name, old=None):
        id_ = old['id'] if old else None
        await self._ensure_unique(verrors, schema_name, 'hostnqn', data['hostnqn'], id_)
        if data.get('dhchap_ctrl_key') and not data.get('dhchap_key'):
            verrors.add(f'{schema_name}.dhchap_ctrl_key',
                        'Cannot configure controller authentication without a host key.')

        # Check any keys supplied
        for keyname in ('dhchap_key', 'dhchap_ctrl_key'):
            key = data.get(keyname)
            if key is not None:
                try:
                    validate_dhchap_key(key)
                except ValueError as e:
                    verrors.add(f'{schema_name}.{keyname}', str(e))

    @api_method(NVMetHostGenerateKeyArgs, NVMetHostGenerateKeyResult, roles=['SHARING_NVME_TARGET_WRITE'])
    async def generate_key(self, dhchap_hash, nqn):
        """
        Generate a secret key that may be used when configuring `host` authentication.
        """
        # We happen to use the same DB mapping as nvme uses for its parameter
        hash_value = DHCHAP_HASH.by_api(dhchap_hash).db
        command = ['nvme', 'gen-dhchap-key', f'-hmac={hash_value}']
        if nqn:
            command.append(f'-nqn={nqn}')
        cp = await run(command, check=False)
        key = cp.stdout.strip().decode("utf-8")
        if cp.returncode:
            raise CallError(
                f'Failed to key with exit code ({cp.returncode}): {cp.stderr.decode()}'
            )
        return key

    @api_method(NVMetHostDhchapDhgroupChoicesArgs, NVMetHostDhchapDhgroupChoicesResult)
    async def dhchap_dhgroup_choices(self):
        """
        Returns possible choices for `dhchap_dhgroup` attribute of `host` create and update.
        None is an additional choice.
        """
        return ['2048-BIT', '3072-BIT', '4096-BIT', '6144-BIT', '8192-BIT']

    @api_method(NVMetHostDhchapHashChoicesArgs, NVMetHostDhchapHashChoicesResult)
    async def dhchap_hash_choices(self):
        """
        Returns possible choices for `dhchap_hash` attribute of `host` create and update.
        """
        return ['SHA-256', 'SHA-384', 'SHA-512']
