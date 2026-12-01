"""Fixtures every layer shares: a flaky API and a client on it."""

import pytest
import pytest_asyncio
from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from aiofetch.client import AiofetchClient
from aiofetch.flaky import FlakyAPI


async def no_wait(seconds: float) -> None:
    """A sleep that returns at once, so a test of backoff takes no time."""


@pytest.fixture
def api():
    return FlakyAPI()


@pytest_asyncio.fixture
async def client(api):
    async with AiofetchClient("http://api.test", transport=api, sleep=no_wait) as client:
        yield client  # the code after yield is teardown: the client is closed here


@pytest.fixture(scope="session")
def telemetry():
    """One SDK for the whole run: OpenTelemetry lets a process set its providers once."""
    spans, reader = InMemorySpanExporter(), InMemoryMetricReader()
    tracer_provider = TracerProvider()
    tracer_provider.add_span_processor(SimpleSpanProcessor(spans))
    trace.set_tracer_provider(tracer_provider)
    metrics.set_meter_provider(MeterProvider(metric_readers=[reader]))
    return spans, reader


@pytest.fixture
def spans(telemetry):
    exporter, _ = telemetry
    exporter.clear()  # each test sees only its own spans
    return exporter
