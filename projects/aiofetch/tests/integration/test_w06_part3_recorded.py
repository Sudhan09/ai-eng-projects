import os
import re
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
import vcr
from vcr.errors import CannotOverwriteExistingCassetteException

from aiofetch.client import AiofetchClient

pytestmark = pytest.mark.integration
CASSETTES = Path(__file__).parent / "cassettes"
KEY = "test-key-0000"  # a stand-in: the cassettes must never hold even this one
ORIGIN = re.compile(rb'"origin": "[^"]*"')  # httpbin echoes the caller's public IP address


def scrub_response(response):
    """httpbin echoes the request back, Authorization and your IP included: scrub the body too."""
    body = response["body"]["string"].replace(KEY.encode(), b"[redacted]")
    response["body"]["string"] = ORIGIN.sub(b'"origin": "[redacted]"', body)
    return response


recorder = vcr.VCR(
    cassette_library_dir=str(CASSETTES),
    record_mode=os.environ.get("VCR_RECORD", "none"),
    match_on=["method", "scheme", "host", "port", "path", "query", "body"],
    filter_headers=[("authorization", "[redacted]")],
    before_record_response=scrub_response,
)


def httpbin(**options):
    headers = {"authorization": f"Bearer {KEY}"}
    return AiofetchClient("https://httpbin.org", headers=headers, sleep=AsyncMock(), **options)


@pytest.mark.asyncio
async def test_a_recorded_call_replays_offline():
    # records anything.yaml when run with VCR_RECORD=once; replays it offline otherwise
    with recorder.use_cassette("anything.yaml"):
        async with httpbin() as client:
            body = await client.get_json("/anything", {"q": "1"})
    assert isinstance(body, dict) and body["args"] == {"q": "1"}


def test_no_cassette_holds_the_key():
    texts = [path.read_text() for path in CASSETTES.glob("*.yaml")]
    assert texts and not [text for text in texts if KEY in text]


@pytest.mark.asyncio
async def test_a_changed_request_is_refused_not_answered_with_an_old_recording():
    with recorder.use_cassette("anything.yaml", record_mode="none"):
        async with httpbin() as client:
            with pytest.raises(CannotOverwriteExistingCassetteException):
                await client.get_json("/anything", {"q": "2"})
