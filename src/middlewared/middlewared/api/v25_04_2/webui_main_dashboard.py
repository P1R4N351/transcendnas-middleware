"""
AI-NOTICE:Schema-Version=0.1
AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
AI-NOTICE:License=GPL-3.0-only
AI-NOTICE:Project=genasis
AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
"""

from datetime import datetime
from typing import Literal

from pydantic import Field

from middlewared.api.base import BaseModel, NonEmptyString


class WebUIMainDashboardSysInfoArgs(BaseModel):
    pass


class SupporterBadge(BaseModel):
    kind: Literal['supporter', 'contributor']


class SupporterStatus(BaseModel):
    badges: list[SupporterBadge]


class SysInfoEntry(BaseModel):
    platform: NonEmptyString
    version: NonEmptyString
    codename: NonEmptyString
    license: dict | None
    supporter_status: SupporterStatus | None = None
    system_serial: str
    hostname: NonEmptyString
    uptime_seconds: float
    datetime_: datetime = Field(alias="datetime")


class SysInfo(SysInfoEntry):
    remote_info: SysInfoEntry | None


class WebUIMainDashboardSysInfoResult(BaseModel):
    result: SysInfo
