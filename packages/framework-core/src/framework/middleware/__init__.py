"""First-party middleware exports."""

from framework.middleware.cors import CORSMiddleware
from framework.middleware.gzip import GZipMiddleware
from framework.middleware.request_logging import RequestLoggingMiddleware
from framework.middleware.security import SecurityMiddleware
from framework.middleware.trusted_host import TrustedHostMiddleware

__all__ = [
    "CORSMiddleware",
    "GZipMiddleware",
    "RequestLoggingMiddleware",
    "SecurityMiddleware",
    "TrustedHostMiddleware",
]
