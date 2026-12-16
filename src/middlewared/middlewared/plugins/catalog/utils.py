# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import os

from middlewared.utils import MIDDLEWARE_RUN_DIR


COMMUNITY_TRAIN = 'community'
IX_APP_NAME = 'ix-app'
OFFICIAL_ENTERPRISE_TRAIN = 'enterprise'
OFFICIAL_LABEL = 'TRUENAS'
OFFICIAL_CATALOG_REPO = 'https://github.com/truenas/apps'
OFFICIAL_CATALOG_BRANCH = 'master'
TMP_IX_APPS_CATALOGS = os.path.join(MIDDLEWARE_RUN_DIR, 'ix-apps/catalogs')


def get_cache_key(label: str) -> str:
    return f'catalog_{label}_train_details'
