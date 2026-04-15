"""Tests for framework.exceptions."""

import pytest
from framework.exceptions import (
    ErrorStatus,
    FrameworkException,
    ImproperlyConfigured,
    MethodNotAllowed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    ValidationError,
    rest_exception_handler,
)
from starlette.responses import JSONResponse


class TestErrorStatus:
    def test_all_values_present(self):
        expected = {
            "NOT_FOUND", "PERMISSION_DENIED", "UNAUTHENTICATED",
            "VALIDATION_FAILED", "METHOD_NOT_ALLOWED", "CONFLICT",
            "RATE_LIMITED", "INTERNAL",
        }
        assert {s.value for s in ErrorStatus} == expected


class TestFrameworkException:
    def test_default_message(self):
        exc = FrameworkException()
        assert exc.message == "An internal error occurred."
        assert exc.status == ErrorStatus.INTERNAL

    def test_custom_message(self):
        exc = FrameworkException("custom error")
        assert exc.message == "custom error"

    def test_details(self):
        exc = FrameworkException("msg", details={"key": "value"})
        assert exc.details == {"key": "value"}

    def test_is_exception(self):
        with pytest.raises(FrameworkException):
            raise FrameworkException("boom")


class TestHttpExceptions:
    def test_not_found_status(self):
        exc = NotFound("user not found")
        assert exc.status == ErrorStatus.NOT_FOUND
        assert exc.message == "user not found"

    def test_permission_denied_status(self):
        exc = PermissionDenied()
        assert exc.status == ErrorStatus.PERMISSION_DENIED

    def test_not_authenticated_status(self):
        exc = NotAuthenticated()
        assert exc.status == ErrorStatus.UNAUTHENTICATED

    def test_validation_error_status(self):
        exc = ValidationError("bad input")
        assert exc.status == ErrorStatus.VALIDATION_FAILED

    def test_method_not_allowed_status(self):
        exc = MethodNotAllowed()
        assert exc.status == ErrorStatus.METHOD_NOT_ALLOWED

    def test_improperly_configured_status(self):
        exc = ImproperlyConfigured("missing SECRET_KEY")
        assert exc.status == ErrorStatus.INTERNAL


class TestRestExceptionHandler:
    def _body(self, response: JSONResponse) -> dict:
        import json
        return json.loads(response.body)

    def test_not_found_maps_to_404(self):
        resp = rest_exception_handler(NotFound("user"))
        assert resp.status_code == 404
        body = self._body(resp)
        assert body["error"] == "NotFound"
        assert body["message"] == "user"

    def test_permission_denied_maps_to_403(self):
        resp = rest_exception_handler(PermissionDenied())
        assert resp.status_code == 403

    def test_unauthenticated_maps_to_401(self):
        resp = rest_exception_handler(NotAuthenticated())
        assert resp.status_code == 401

    def test_validation_maps_to_422(self):
        resp = rest_exception_handler(ValidationError("bad"))
        assert resp.status_code == 422

    def test_method_not_allowed_maps_to_405(self):
        resp = rest_exception_handler(MethodNotAllowed())
        assert resp.status_code == 405

    def test_internal_maps_to_500(self):
        resp = rest_exception_handler(FrameworkException())
        assert resp.status_code == 500

    def test_details_included(self):
        resp = rest_exception_handler(NotFound("x", details={"id": 1}))
        body = self._body(resp)
        assert body["details"] == {"id": 1}
