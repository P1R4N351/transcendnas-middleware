# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import os

import middlewared.sqlalchemy as sa

from middlewared.api import api_method
from middlewared.api.current import (
    CatalogEntry, CatalogUpdateArgs, CatalogUpdateResult, CatalogTrainsArgs, CatalogTrainsResult,
)
from middlewared.plugins.docker.state_utils import catalog_ds_path, CATALOG_DATASET_NAME
from middlewared.service import ConfigService, private, ValidationErrors
from .utils import OFFICIAL_LABEL, TMP_IX_APPS_CATALOGS


class CatalogModel(sa.Model):
    __tablename__ = 'services_catalog'

    label = sa.Column(sa.String(255), nullable=False, unique=True, primary_key=True)
    preferred_trains = sa.Column(sa.JSON(list))


class CatalogService(ConfigService):

    class Config:
        datastore = 'services.catalog'
        datastore_extend = 'catalog.extend'
        datastore_extend_context = 'catalog.extend_context'
        datastore_primary_key = 'label'
        datastore_primary_key_type = 'string'
        cli_namespace = 'app.catalog'
        namespace = 'catalog'
        role_prefix = 'CATALOG'
        entry = CatalogEntry

    @private
    def extend(self, data, context):
        data.update({
            'id': data['label'],
            'location': context['catalog_dir'],
        })
        return data

    @api_method(CatalogTrainsArgs, CatalogTrainsResult, roles=['CATALOG_READ'])
    async def trains(self):
        """
        Retrieve available trains.
        """
        return list(await self.middleware.call('catalog.apps', {'cache': True, 'cache_only': True}))

    @private
    async def extend_context(self, rows, extra):
        if await self.dataset_mounted():
            catalog_dir = catalog_ds_path()
        else:
            # FIXME: This can eat lots of memory if it's a large catalog
            catalog_dir = TMP_IX_APPS_CATALOGS

        return {
            'catalog_dir': catalog_dir,
        }

    @private
    async def dataset_mounted(self):
        if docker_ds := (await self.middleware.call('docker.config'))['dataset']:
            return bool(await self.middleware.call(
                'filesystem.mount_info', [
                    ['mount_source', '=', os.path.join(docker_ds, CATALOG_DATASET_NAME)],
                    ['fs_type', '=', 'zfs'],
                ],
            ))

        return False

    @private
    async def common_validation(self, schema, data):
        verrors = ValidationErrors()
        if not data['preferred_trains']:
            verrors.add(
                f'{schema}.preferred_trains',
                'At least 1 preferred train must be specified.'
            )
        verrors.check()

    @api_method(CatalogUpdateArgs, CatalogUpdateResult)
    async def do_update(self, data):
        """
        Update catalog preferences.
        """
        await self.common_validation('catalog_update', data)

        await self.middleware.call('datastore.update', self._config.datastore, OFFICIAL_LABEL, data)

        return await self.config()

    @private
    async def update_train_for_enterprise(self):
        """Retain the migration API without changing operator-selected trains."""
