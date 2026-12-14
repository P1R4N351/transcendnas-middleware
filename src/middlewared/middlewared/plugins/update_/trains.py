# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import json
import os
import re

from aiohttp import ClientResponseError, ClientSession, ClientTimeout

from middlewared.service import CallError, private, Service
from middlewared.utils.network import INTERNET_TIMEOUT
from middlewared.utils.functools_ import cache
from .utils import can_update, scale_update_server, SCALE_MANIFEST_FILE
from .profiles import profile_allows


class UpdateService(Service):
    opts = {'raise_for_status': True, 'trust_env': True, 'timeout': ClientTimeout(INTERNET_TIMEOUT)}
    @private
    @cache
    def get_manifest_file(self):
        with open(SCALE_MANIFEST_FILE) as f:
            return json.load(f)

    @private
    async def fetch(self, url, missing_ok=False):
        async with ClientSession(**self.opts) as client:
            try:
                async with client.get(url) as resp:
                    return await resp.json()
            except ClientResponseError as e:
                if missing_ok and e.status == 404:
                    return None
                raise CallError(f'Error while fetching update manifest: {e}')

    @private
    async def get_scale_update(self, train, current_version):
        if not (server := scale_update_server()):
            return {"status": "UNAVAILABLE"}
        if not re.fullmatch(r'genasis-[0-9]+\.[0-9]+-[A-Za-z0-9_-]+', train):
            raise CallError('Invalid geNASis update train')

        selected_profile = (await self.middleware.call('datastore.config', 'system.update'))['upd_profile']
        trains_data = await self.get_trains_data()
        feed_train = trains_data['trains'].get(train)
        if not isinstance(feed_train, dict) or not profile_allows(feed_train.get('profile'), selected_profile):
            return {"status": "UNAVAILABLE"}

        releases = await self.fetch(f"{server}/{train}/releases.json", missing_ok=True)
        if releases is None:
            # Feeds generated before release history support publish one manifest per train.
            legacy = await self.fetch(f"{server}/{train}/manifest.json")
            releases = {legacy.get('version'): legacy}
        if not isinstance(releases, dict):
            raise CallError('Invalid update release index')

        new_manifest = None
        for version, candidate in releases.items():
            if not isinstance(version, str) or not isinstance(candidate, dict) or candidate.get('version') != version:
                raise CallError('Invalid update release record')
            if not profile_allows(candidate.get('profile'), selected_profile) or not can_update(current_version, version):
                continue
            if new_manifest is None or can_update(new_manifest['version'], version):
                new_manifest = candidate
        if new_manifest is None:
            return {"status": "UNAVAILABLE"}
        filename = new_manifest.get('filename')
        checksum = new_manifest.get('checksum')
        if (not isinstance(filename, str) or filename != os.path.basename(filename)
                or not filename.endswith('.update') or not isinstance(checksum, str)
                or not re.fullmatch(r'[0-9a-fA-F]{64}', checksum)
                or not isinstance(new_manifest.get('filesize'), int) or new_manifest['filesize'] <= 0):
            raise CallError('Invalid update release manifest')

        return {
            "status": "AVAILABLE",
            "changes": [{
                "operation": "upgrade",
                "old": {
                    "name": "geNASis",
                    "version": current_version,
                },
                "new": {
                    "name": "geNASis",
                    "version": new_manifest["version"],
                }
            }],
            "notice": None,
            "notes": None,
            "release_notes_url": new_manifest.get("release_notes_url") or await self.middleware.call(
                "system.release_notes_url", new_manifest["version"]
            ),
            "changelog": new_manifest["changelog"],
            "version": new_manifest["version"],
            "filename": new_manifest["filename"],
            "filesize": new_manifest["filesize"],
            "checksum": new_manifest["checksum"],
            "train": train,
        }

    @private
    async def get_trains_data(self):
        current_train = (await self.middleware.call("update.get_manifest_file"))["train"]
        if not (server := scale_update_server()):
            return {
                "current_train": current_train,
                "trains": {current_train: {"description": "geNASis [release]: manual update files"}},
                "trains_redirection": {},
            }

        return {"current_train": current_train, **(await self.fetch(f"{server}/trains.json"))}

    @private
    async def check_train(self, train):
        old_vers = (await self.middleware.call("update.get_manifest_file"))["version"]
        return await self.middleware.call("update.get_scale_update", train, old_vers)
