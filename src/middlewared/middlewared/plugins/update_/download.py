# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

import errno
import hashlib
import itertools
import os
import re
import time

import requests
import requests.exceptions

from middlewared.service import CallError, private, Service
from middlewared.utils.size import format_size

from .utils import DOWNLOAD_UPDATE_FILE, scale_update_server


class UpdateService(Service):
    @private
    def download_impl_scale(self, job, train, location, progress_proportion):
        job.set_progress(0, "Retrieving update manifest")

        train_check = self.middleware.call_sync("update.check_train", train)
        if train_check["status"] == "AVAILABLE":
            dst = os.path.join(location, DOWNLOAD_UPDATE_FILE)
            partial_checksum_path = f'{dst}.sha256'
            try:
                with open(dst, "rb") as f:
                    job.set_progress(0, "Verifying existing update")
                    checksum = hashlib.file_digest(f, "sha256").hexdigest()
            except FileNotFoundError:
                pass
            else:
                if checksum == train_check["checksum"]:
                    return True
                resume_ok = False
                if os.path.getsize(dst) < train_check['filesize']:
                    try:
                        with open(partial_checksum_path) as marker:
                            resume_ok = marker.read().strip() == train_check['checksum']
                    except FileNotFoundError:
                        pass
                if resume_ok:
                    self.logger.info("Resuming incomplete update file")
                else:
                    self.logger.warning("Discarding update prefix without matching manifest checksum")
                    os.unlink(dst)

            existing_size = os.path.getsize(dst) if os.path.exists(dst) else 0
            if not existing_size:
                with open(partial_checksum_path, 'w') as marker:
                    marker.write(train_check['checksum'] + '\n')
            st = os.statvfs(location)
            avail = st.f_bavail * st.f_frsize

            # Reserve only the bytes still to download, plus 500 MiB.
            required_size = train_check["filesize"] - existing_size + 500 * 1024**2
            if required_size > avail:
                raise CallError(
                    f"{location}: insufficient available space: {format_size(avail)}, "
                    f"required: {format_size(required_size)}", errno.ENOSPC
                )

            for i in itertools.count(1):
                with open(dst, "ab") as f:
                    download_start = time.monotonic()
                    progress = None
                    try:
                        start = os.path.getsize(dst)
                        with requests.get(
                            f"{scale_update_server()}/{train}/{train_check['filename']}",
                            stream=True,
                            timeout=30,
                            headers={"Range": f"bytes={start}-"}
                        ) as r:
                            r.raise_for_status()
                            if r.status_code == 206:
                                content_range = r.headers.get('Content-Range', '')
                                if not re.fullmatch(rf'bytes {start}-[0-9]+/[0-9]+', content_range):
                                    raise CallError(f'Invalid update Content-Range: {content_range!r}')
                            elif start:
                                # The server ignored Range. Replace the partial file, never append a full image.
                                f.seek(0)
                                f.truncate()
                                start = 0
                            total = train_check['filesize']
                            for chunk in r.iter_content(chunk_size=8 * 1024 * 1024):
                                progress = f.tell()

                                job.set_progress(
                                    progress / total * progress_proportion,
                                    f'Downloading update: {format_size(total)} at '
                                    f'{format_size(progress / (time.monotonic() - download_start))}/s'
                                )

                                f.write(chunk)
                            break
                    except Exception as e:
                        if i < 5 and progress and any(ee in str(e) for ee in ("ECONNRESET", "ETIMEDOUT")):
                            self.middleware.logger.warning("Recoverable update download error: %r", e)
                            time.sleep(2)
                            continue

                        raise

            size = os.path.getsize(dst)
            if size != total:
                os.unlink(dst)
                raise CallError(f'Downloaded update file mismatch ({size} != {total})')

            with open(dst, 'rb') as f:
                checksum = hashlib.file_digest(f, 'sha256').hexdigest()
            if checksum != train_check['checksum']:
                os.unlink(dst)
                raise CallError('Downloaded update checksum mismatch')

            return True

        return False
