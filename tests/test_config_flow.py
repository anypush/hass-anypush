"""Tests for the anypush config flow."""

from collections.abc import Generator
import logging

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.anypush.api import channel_id
from custom_components.anypush.const import CONF_ADDRESS, CONF_TOKEN, DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import FAKE_ADDRESS, FAKE_TOKEN, OTHER_FAKE_TOKEN


@pytest.fixture(autouse=True)
def no_token_in_log(caplog: pytest.LogCaptureFixture) -> Generator[None]:
    """No step of the flow, or the setup it starts, logs a token."""
    caplog.set_level(logging.DEBUG)
    yield
    # In teardown, caplog.records is the teardown phase only: read the others.
    records = caplog.get_records("setup") + caplog.get_records("call")
    assert records, "nothing was captured: the check would prove nothing"
    formatter = logging.Formatter()
    text = "\n".join(formatter.format(record) for record in records)
    for token in (FAKE_TOKEN, OTHER_FAKE_TOKEN):
        assert token not in text


async def _start(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}
    return result["flow_id"]


@pytest.mark.parametrize(
    "address",
    [
        FAKE_ADDRESS,
        f"{FAKE_ADDRESS}/",
        f"  {FAKE_ADDRESS}  ",
        f"HTTPS://AnyPush.App/h/{FAKE_TOKEN}",
        FAKE_TOKEN,
        f" {FAKE_TOKEN}\n",
    ],
    ids=["address", "trailing-slash", "spaces", "host-case", "bare-token", "token-ws"],
)
async def test_create_entry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, address: str
) -> None:
    """A channel address or a bare token creates an entry; nothing is sent."""
    flow_id = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        flow_id, {CONF_NAME: " Front door ", CONF_ADDRESS: address}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Front door"
    assert result["data"] == {CONF_TOKEN: FAKE_TOKEN}
    entry = result["result"]
    assert entry.unique_id == channel_id(FAKE_TOKEN)
    assert FAKE_TOKEN not in entry.unique_id
    assert FAKE_TOKEN not in entry.title
    # Setup validates the shape locally and sends no test notification.
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    "address",
    [
        "",
        "   ",
        "https://anypush.app/h/tooshort",
        f"https://anypush.app/h/{'a' * 53}",
        f"http://anypush.app/h/{FAKE_TOKEN}",
        f"https://example.com/h/{FAKE_TOKEN}",
        f"https://anypush.app.example.com/h/{FAKE_TOKEN}",
        f"https://anypush.app/x/{FAKE_TOKEN}",
        f"https://anypush.app/h/{FAKE_TOKEN}/0",
        f"https://anypush.app/h/{FAKE_TOKEN}?a=1",
        FAKE_TOKEN.upper(),
        "fake1fake1fake1fake1fake1",
        "https://anypush.app/h/YOUR_CHANNEL_TOKEN",
    ],
)
async def test_invalid_address(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, address: str
) -> None:
    """A wrong shape shows an error, and the flow recovers."""
    flow_id = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        flow_id, {CONF_NAME: "Front door", CONF_ADDRESS: address}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_ADDRESS: "invalid_address"}

    result = await hass.config_entries.flow.async_configure(
        flow_id, {CONF_NAME: "Front door", CONF_ADDRESS: FAKE_ADDRESS}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert aioclient_mock.call_count == 0


async def test_name_required(hass: HomeAssistant) -> None:
    """A blank name shows an error."""
    flow_id = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        flow_id, {CONF_NAME: "   ", CONF_ADDRESS: FAKE_ADDRESS}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_NAME: "name_required"}

    result = await hass.config_entries.flow.async_configure(
        flow_id, {CONF_NAME: "Garage", CONF_ADDRESS: FAKE_ADDRESS}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Garage"


@pytest.mark.parametrize("address", [FAKE_ADDRESS, FAKE_TOKEN])
async def test_duplicate_channel(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, address: str
) -> None:
    """The same channel, as address or as token, can be added only once."""
    mock_config_entry.add_to_hass(hass)
    flow_id = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        flow_id, {CONF_NAME: "Another name", CONF_ADDRESS: address}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_second_channel(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """A different channel gets its own entry."""
    mock_config_entry.add_to_hass(hass)
    flow_id = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        flow_id, {CONF_NAME: "Backups", CONF_ADDRESS: OTHER_FAKE_TOKEN}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_TOKEN: OTHER_FAKE_TOKEN}
    assert len(hass.config_entries.async_entries(DOMAIN)) == 2
