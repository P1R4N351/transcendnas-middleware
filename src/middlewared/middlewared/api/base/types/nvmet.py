# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import re
from typing import Annotated
from uuid import UUID

from annotated_types import MaxLen, MinLen
from pydantic import AfterValidator

__all__ = ["NQN", "SubsystemNQN", "validate_subsystem_nqn"]

MIN_NQN_LEN = 11
MAX_NQN_LEN = 223

NVMET_NQN_UUID_PREFIX = "nqn.2014-08.org.nvmexpress:uuid:"
NVMET_NQN_UUID_PREFIX_LEN = 32
NVMET_DISCOVERY_NQN = "nqn.2014-08.org.nvmexpress.discovery"
UUID_STRING_LEN = 36
NVMET_NQN_UUID_LEN = NVMET_NQN_UUID_PREFIX_LEN + UUID_STRING_LEN

NQN_DATE_PATTERN = re.compile(r"^nqn\.\d{4}-\d{2}\..*")
DOMAIN_PATTERN = re.compile(r'^((?!-)[A-Za-z0-9-]{1,63}(?<!-)\.)+[A-Za-z]{2,}$')


def _validate_nqn(nqn: str):
    if any(char in '/\\' or ord(char) < 32 or ord(char) == 127 for char in nqn):
        raise ValueError('NQN must not contain path separators or control characters')
    if nqn == NVMET_DISCOVERY_NQN:
        return nqn
    elif nqn.startswith(NVMET_NQN_UUID_PREFIX):
        if len(nqn) != NVMET_NQN_UUID_LEN:
            raise ValueError(f'{nqn}: uuid is incorrect length')
        UUID(nqn[NVMET_NQN_UUID_PREFIX_LEN:])
    elif nqn.startswith("nqn."):
        if not NQN_DATE_PATTERN.match(nqn):
            raise ValueError(f'{nqn}: must start with "nqn.YYYY-MM.<reverse.domain>"')
        if not nqn[12:] or '.' not in nqn[12:]:
            raise ValueError(f'{nqn}: must start with "nqn.YYYY-MM.<reverse.domain>" - domain missing')
        reverse_domain = nqn[12:].split(':', 1)[0]
        domain_parts = reverse_domain.split('.')
        domain_parts.reverse()
        if not DOMAIN_PATTERN.match('.'.join(domain_parts)):
            raise ValueError(f'{nqn}: domain does not appear to be valid')
    else:
        raise ValueError(f'{nqn}: must start with "nqn"')
    return nqn


NQN = Annotated[str, MinLen(MIN_NQN_LEN), MaxLen(MAX_NQN_LEN), AfterValidator(_validate_nqn)]


def validate_subsystem_nqn(nqn: str):
    _validate_nqn(nqn)
    if nqn == NVMET_DISCOVERY_NQN:
        raise ValueError('The discovery NQN cannot be used for a data subsystem')
    return nqn


SubsystemNQN = Annotated[NQN, AfterValidator(validate_subsystem_nqn)]
