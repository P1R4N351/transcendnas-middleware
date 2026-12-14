# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=genasis
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware

"""Versioned failover reboot response models for the published 25.04 API.

The response shape is documented at:
https://api.truenas.com/v25.04.2/api_methods_failover.reboot.info.html
"""

from middlewared.api.base import BaseModel, single_argument_result
from .system_reboot import RebootInfo

__all__ = (
    'FailoverRebootInfoArgs',
    'FailoverRebootInfoResult',
    'FailoverRebootOtherNodeArgs',
    'FailoverRebootOtherNodeResult',
)


class FailoverRebootInfoArgs(BaseModel):
    """The status call takes no arguments."""


@single_argument_result
class FailoverRebootInfoResult(BaseModel):
    this_node: RebootInfo
    other_node: RebootInfo | None


class FailoverRebootOtherNodeArgs(BaseModel):
    """The other-node reboot call takes no arguments in the 25.04 API."""


class FailoverRebootOtherNodeResult(BaseModel):
    result: None
