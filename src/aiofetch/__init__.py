import logging

from ._version import __version__
from .client import AiofetchClient
from .fake import FakeTransport
from .flaky import FlakyAPI
from .models import ApiError, Item, ItemFound, ItemMissing, ItemMoved, PageRequest
from .results import Result
from .settings import Settings, get_settings
from .storage import ReadStats, read_jsonl, write_jsonl
from .transport import HttpTransport, HttpxTransport, Response

__all__ = [
    "AiofetchClient",
    "ApiError",
    "FakeTransport",
    "FlakyAPI",
    "HttpTransport",
    "HttpxTransport",
    "Item",
    "ItemFound",
    "ItemMissing",
    "ItemMoved",
    "PageRequest",
    "ReadStats",
    "Response",
    "Result",
    "Settings",
    "__version__",
    "get_settings",
    "read_jsonl",
    "write_jsonl",
]

logging.getLogger("aiofetch").addHandler(logging.NullHandler())  # the app decides where logs go
