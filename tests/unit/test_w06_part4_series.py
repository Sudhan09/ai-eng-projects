import pytest

from aiofetch.client import AiofetchClient
from aiofetch.flaky import FlakyAPI


@pytest.mark.asyncio
async def test_two_hundred_ids_make_one_metric_series_not_two_hundred(telemetry):
    _, reader = telemetry
    async with AiofetchClient("https://api.test", transport=FlakyAPI()) as client:
        for n in range(200):
            await client.get_json(f"/cardinality/{n}")
    points = [
        point
        for metric in reader.get_metrics_data().resource_metrics[0].scope_metrics[0].metrics
        if metric.name == "aiofetch.requests"
        for point in metric.data.data_points
        if point.attributes["url.template"].startswith("/cardinality")
    ]
    assert len(points) == 1 and points[0].value == 200
