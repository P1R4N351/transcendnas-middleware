# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import enum


class RDMAprotocols(enum.Enum):
    NFS = 'NFS'
    ISER = 'ISER'
    NVMET = 'NVMET'

    def values():
        return [a.value for a in RDMAprotocols]
