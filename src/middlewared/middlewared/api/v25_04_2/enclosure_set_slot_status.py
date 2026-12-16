# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=AGPL-3.0-or-later
# AI-NOTICE:Project=genasis
"""Generic drive-bay identify-light API."""

from typing import Annotated, Literal

from pydantic import Field

from middlewared.api.base import BaseModel


__all__ = ['EnclosureSetSlotStatusArgs', 'EnclosureSetSlotStatusResult']


class EnclosureSetSlotStatusData(BaseModel):
    enclosure_id: str
    slot: Annotated[int, Field(ge=0)]
    status: Literal['ON', 'OFF', 'CLEAR']


class EnclosureSetSlotStatusArgs(BaseModel):
    data: EnclosureSetSlotStatusData


class EnclosureSetSlotStatusResult(BaseModel):
    result: None
