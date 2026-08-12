"""Regression tests for previously broken behaviour.

Each test here guards a specific defect, so please keep the reference to the
original problem in the docstring when touching them.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from custom_components.vzug import config_flow
from custom_components.vzug.api import AggCategory, VZugApi, parse_api_version


@pytest.fixture
def vzug_api():
    """Create a VZugApi instance for testing."""
    return VZugApi(base_url="http://example.com")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1.8.0", (1, 8, 0)),
        ("1.7.0", (1, 7, 0)),
        ("2.0", (2, 0)),
        # devices that omit 'apiVersion' used to crash the whole setup with a
        # ValueError from int("")
        ("", ()),
        ("not-a-version", ()),
        ("1.8.x", (1, 8)),
    ],
)
def test_parse_api_version_never_raises(raw, expected):
    """A missing or malformed apiVersion must not abort device setup."""
    assert parse_api_version(raw) == expected


def test_parse_api_version_keeps_update_support_detection():
    """The parsed tuple still has to order correctly against the 1.7.0 gate."""
    assert parse_api_version("1.8.0") >= (1, 7, 0)
    assert not parse_api_version("1.5.0") >= (1, 7, 0)
    # an unknown version must not be treated as 'supports everything'
    assert not parse_api_version("") >= (1, 7, 0)


@pytest.mark.asyncio
async def test_transport_error_retry_loop_terminates(vzug_api):
    """Transport errors must exhaust 'attempts' instead of looping forever.

    The retry loop used to 'continue' on httpx.TransportError, which skipped
    the attempt counter and spun indefinitely whenever a device was offline.
    """
    with patch.object(vzug_api._client, "get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = httpx.TransportError("Connection failed")

        with pytest.raises(httpx.TransportError):
            async with asyncio.timeout(10):
                await vzug_api._command(
                    "ai", command="test", attempts=3, retry_delay=0
                )

        assert mock_get.call_count == 3


@pytest.mark.asyncio
async def test_transport_error_falls_back_to_default(vzug_api):
    """The bounded retry loop still honours 'value_on_err'."""
    with patch.object(vzug_api._client, "get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = httpx.TransportError("Connection failed")

        async with asyncio.timeout(10):
            result = await vzug_api._command(
                "ai",
                command="test",
                attempts=2,
                retry_delay=0,
                value_on_err=dict,
            )

        assert result == {}
        assert mock_get.call_count == 2


@pytest.mark.asyncio
async def test_aclose_closes_http_client(vzug_api):
    """Shared.async_shutdown relies on this to avoid leaking connections."""
    with patch.object(
        vzug_api._client, "aclose", new_callable=AsyncMock
    ) as mock_aclose:
        await vzug_api.aclose()

    mock_aclose.assert_awaited_once()


@pytest.mark.asyncio
async def test_aggregate_config_maps_commands_to_their_category(vzug_api):
    """Fetching categories concurrently must not mix up their commands."""
    categories = {"CAT_A": ["CMD_A1", "CMD_A2"], "CAT_B": ["CMD_B1"]}

    async def fake_command(component, *, command, params=None, **kwargs):
        value = (params or {}).get("value")
        match command:
            case "getCategories":
                return list(categories)
            case "getCategory":
                return {"description": f"desc of {value}"}
            case "getCommands":
                return categories[value]
            case "getCommand":
                return {"command": value, "type": "status"}
        raise AssertionError(f"unexpected command {command}")

    with patch.object(vzug_api, "_command", side_effect=fake_command):
        result = await vzug_api.aggregate_config()

    assert list(result) == ["CAT_A", "CAT_B"]
    for key, command_keys in categories.items():
        category = result[key]
        assert isinstance(category, AggCategory)
        assert category.description == f"desc of {key}"
        assert list(category.commands) == command_keys


def test_options_flow_is_reachable_from_the_config_flow():
    """Home Assistant only shows 'Configure' when the ConfigFlow exposes this.

    The handler used to be a module level function in __init__.py, where Home
    Assistant never looks for it, so the options were unreachable from the UI.
    """
    handler = config_flow.ConfigFlow.async_get_options_flow(MagicMock())

    assert isinstance(handler, config_flow.OptionsFlowHandler)
