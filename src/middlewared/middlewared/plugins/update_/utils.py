# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
# -*- coding=utf-8 -*-
import configparser
import itertools
import os
import re

from middlewared.utils import MIDDLEWARE_RUN_DIR

SCALE_MANIFEST_FILE = "/data/manifest.json"
DOWNLOAD_UPDATE_FILE = "update.sqsh"
UPLOAD_LOCATION = os.path.join(MIDDLEWARE_RUN_DIR, "upload_image")
SEP = re.compile(r"[-.]")


def can_update(old_version, new_version):
    for x, y in itertools.zip_longest(SEP.split(old_version), SEP.split(new_version), fillvalue=''):
        if x.startswith('U') and x[1:].isdigit():
            x = x[1:]
        if y.startswith('U') and y[1:].isdigit():
            y = y[1:]

        for special in ['CUSTOM']:
            if x == special and y != special:
                return False
            elif x != special and y == special:
                return True

        if not x.isdigit() and (y.isdigit() or y == ''):
            return True
        if (x.isdigit() or x == '') and not y.isdigit():
            return False

        if x == 'MASTER' and y != 'MASTER':
            return False
        elif x != 'MASTER' and y == 'MASTER':
            return True

        if (x == 'INTERNAL') != (y == 'INTERNAL'):
            return True

        if x.isdigit() and y.isdigit():
            x = int(x)
            y = int(y)

        if x < y:
            return True
        if x > y:
            return False

    return False


def scale_update_server():
    cfp = configparser.ConfigParser()
    cfp.read("/data/update.conf")
    # A fork must not follow a vendor update channel unless the operator
    # deliberately configures that channel. Manual update files work without it.
    return cfp.get("Defaults", "url", fallback="").strip().rstrip("/") or None
