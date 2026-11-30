"""The two lists of notifications that are not paginated (docs/adr/0102).

The channels and the push devices of the caller are bounded by the server, so the lists
stay a plain JSON array in v1, the shape clients already read. The tests fix both the
shape and the ceiling: a change to either is a decision, not a side effect.
"""

from collections.abc import Iterator

import pytest
from django.test.utils import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from housecairn.accounts.models import User
from housecairn.notifications import devices, services
from housecairn.notifications.models import MAX_CHANNELS, MAX_DEVICES
from tests.test_webpush import Browser

pytestmark = pytest.mark.django_db

CHANNELS = "api-v1:notification-channel-list"
DEVICES = "api-v1:push-device-list"


@pytest.fixture(autouse=True)
def _on() -> Iterator[None]:
    with override_settings(
        HOUSECAIRN_NOTIFICATIONS_ENABLED=True,
        HOUSECAIRN_WEBPUSH_ENABLED=True,
    ):
        yield


@pytest.fixture
def api(alice: User) -> APIClient:
    client = APIClient()
    client.force_login(alice)
    return client


def test_the_ceilings_are_the_documented_ones() -> None:
    assert (MAX_CHANNELS, MAX_DEVICES) == (10, 5)


def test_channels_are_a_plain_list_up_to_the_ceiling(alice: User, api: APIClient) -> None:
    for n in range(MAX_CHANNELS):
        added = api.post(
            reverse(CHANNELS),
            {"name": f"Channel {n}", "url": f"tgram://123456789:fixture-not-a-token/{n}"},
            format="json",
        )
        assert added.status_code == 201
    listed = api.get(reverse(CHANNELS))
    assert listed.status_code == 200
    assert isinstance(listed.json(), list)
    assert len(listed.json()) == MAX_CHANNELS

    over = api.post(
        reverse(CHANNELS),
        {"name": "One too many", "url": "tgram://123456789:fixture-not-a-token/99"},
        format="json",
    )
    assert over.status_code == 400
    assert services.channels_of(alice).count() == MAX_CHANNELS
    assert len(api.get(reverse(CHANNELS)).json()) == MAX_CHANNELS


def test_devices_are_a_plain_list_up_to_the_ceiling(alice: User, api: APIClient) -> None:
    endpoint = "https://fcm.googleapis.com/fcm/send/fixture-{}"
    for n in range(MAX_DEVICES):
        added = api.post(
            reverse(DEVICES), Browser(endpoint.format(n)).subscription(f"Phone {n}"), format="json"
        )
        assert added.status_code == 201
    listed = api.get(reverse(DEVICES))
    assert listed.status_code == 200
    assert isinstance(listed.json(), list)
    assert len(listed.json()) == MAX_DEVICES

    over = api.post(
        reverse(DEVICES), Browser(endpoint.format("over")).subscription("Extra"), format="json"
    )
    assert over.status_code == 400
    assert devices.devices_of(alice).count() == MAX_DEVICES
    assert len(api.get(reverse(DEVICES)).json()) == MAX_DEVICES
