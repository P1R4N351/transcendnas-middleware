# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import functools
from typing import Annotated, Literal

import pydantic
from pydantic import AfterValidator, Field

__all__ = ["TcpPort", "exclude_tcp_ports", "IPvAnyAddress"]


def _exclude_port_validation(value: int, *, ports: list[int]) -> int:
    if value in ports:
        raise ValueError(
            f'{value} is a reserved for internal use. Please select another value.'
        )
    return value


def exclude_tcp_ports(ports: list[int]):
    return functools.partial(_exclude_port_validation, ports=ports or [])


TcpPort = Annotated[int, Field(ge=1, le=65535)]


def _validate_ipaddr(address: str) -> str:
    return str(pydantic.IPvAnyAddress(address))


IPvAnyAddress = Literal[''] | Annotated[str, AfterValidator(_validate_ipaddr)]
