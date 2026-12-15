# AI-NOTICE:Schema-Version=0.1
# AI-NOTICE:Copyright-Holder=Transcend Spectrum Inc.
# AI-NOTICE:License=LGPL-3.0-only
# AI-NOTICE:Project=truenas-middleware
# AI-NOTICE:Repository=https://github.com/pi0n00r/truenas-middleware
import json

from pydantic import Secret
import pytest

from middlewared.api.base import BaseModel, LongString
from middlewared.api.base.handler.accept import accept_params
from middlewared.service_exception import ValidationErrors


@pytest.mark.parametrize("type,value,error", [
    (str, "0" * 2000, "String should have at most 1024 characters")
])
def test_base_types(type, value, error):
    class Model(BaseModel):
        param: type

    with pytest.raises(ValidationErrors) as ve:
        assert accept_params(Model, [value])

    assert ve.value.errors[0].errmsg == error


class LongStringMethodArgs(BaseModel):
    str: LongString
    dict: "LongStringDict"


class LongStringDict(BaseModel):
    str: LongString
    list: list[LongString]


def test_long_string():
    data = ["test1" * 1000, {"str": "test2" * 1000, "list": ["test3" * 1000, "test4" * 1000]}]
    assert accept_params(LongStringMethodArgs, data) == data


class SecretLongStringMethodArgs(BaseModel):
    password: Secret[LongString]


def test_secret_long_string():
    assert accept_params(SecretLongStringMethodArgs, ["test"]) == ["test"]


class NestedSecretResult(BaseModel):
    password: Secret[str]
    history: Secret[list[str]]
    nested: list[Secret[str]]


@pytest.mark.parametrize("expose_secrets,expected", [
    (True, {"password": "password", "history": ["old"], "nested": ["inside"]}),
    (False, {"password": "********", "history": "********", "nested": ["********"]}),
])
def test_secret_result_is_json_serializable(expose_secrets, expected):
    result = NestedSecretResult(password="password", history=["old"], nested=["inside"]).model_dump(
        context={"expose_secrets": expose_secrets},
    )
    assert result == expected
    json.dumps(result)


class LongStringDefaultMethodArgs(BaseModel):
    str: LongString = ""


def test_long_string_default():
    assert accept_params(LongStringDefaultMethodArgs, []) == [""]
