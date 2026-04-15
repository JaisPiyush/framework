"""Tests for framework.responses."""

import json

from framework.responses import JsonResponse, finalize_response
from framework.validation import Schema
from starlette.responses import RedirectResponse


class TestJsonResponse:
    def _body(self, resp):  # type: ignore[no-untyped-def]
        return json.loads(resp.body)

    def test_dict_content(self):
        resp = JsonResponse({"key": "value"})
        assert self._body(resp) == {"key": "value"}

    def test_status_code(self):
        resp = JsonResponse({}, status_code=201)
        assert resp.status_code == 201

    def test_pydantic_model_auto_dump(self):
        class Out(Schema):
            x: int

        resp = JsonResponse(Out(x=5))
        assert self._body(resp) == {"x": 5}

    def test_list_of_pydantic_models(self):
        class Item(Schema):
            n: int

        resp = JsonResponse([Item(n=1), Item(n=2)])
        assert self._body(resp) == [{"n": 1}, {"n": 2}]

    def test_schema_kwarg_validates(self):
        class Out(Schema):
            msg: str

        resp = JsonResponse({"msg": "hi"}, schema=Out)
        assert self._body(resp) == {"msg": "hi"}


class TestFinalizeResponse:
    def test_response_passthrough(self):
        r = RedirectResponse(url="/new")
        result = finalize_response(r, return_schema=None)
        assert result is r

    def test_dict_becomes_json(self):
        result = finalize_response({"a": 1}, return_schema=None)
        assert isinstance(result, JsonResponse)
        assert json.loads(result.body) == {"a": 1}

    def test_pydantic_model_becomes_json(self):
        class Out(Schema):
            v: int

        result = finalize_response(Out(v=42), return_schema=Out)
        body = json.loads(result.body)
        assert body == {"v": 42}

    def test_list_of_models(self):
        class Item(Schema):
            n: int

        result = finalize_response([Item(n=1), Item(n=2)], return_schema=None)
        body = json.loads(result.body)
        assert body == [{"n": 1}, {"n": 2}]

    def test_redirect_passthrough(self):
        redir = RedirectResponse(url="/other")
        assert finalize_response(redir, return_schema=None) is redir
