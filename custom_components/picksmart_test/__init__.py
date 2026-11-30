"""Experimental Picksmart panel switching; never sends the save command."""
import asyncio
import logging
import struct

import voluptuous as vol
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError

DOMAIN = "picksmart_test"
CHAR = "00001337-0000-1000-8000-00805f9b34fb"
_LOGGER = logging.getLogger(__name__)
PROFILES = {
    "a": (0x0201, 0, 0x0304, 0),
    "b": (0x0310, 0, 0x0210, 0),
    "both": (0x0201, 0x0310, 0x0304, 0x0210),
}
CONFIG_SCHEMA = vol.Schema({vol.Optional(DOMAIN): vol.Schema({})}, extra=vol.ALLOW_EXTRA)
SERVICE_SCHEMA = vol.Schema({
    vol.Required("address"): vol.Match(r"(?i)^(?:[0-9a-f]{2}:){5}[0-9a-f]{2}$"),
    vol.Required("panel"): vol.In(["read", "a", "b", "both"]),
})


def describe(config):
    if len(config) != 93:
        raise HomeAssistantError(f"Expected 93-byte v2 configuration, got {len(config)}")
    pins = struct.unpack_from("<10H", config, 44)
    names = ("reset", "dc", "busy", "busys", "cs", "css", "clk", "mosi", "enable", "enable1")
    return {name: f"0x{value:04X}" for name, value in zip(names, pins)}


def select_profile(config, panel):
    describe(config)
    if (struct.unpack_from("<HH", config, 0) != (0xFFFF, 0x0055)
            or struct.unpack_from("<HH", config, 9) != (480, 800)
            or config[4] != 1
            or config[17] != 2):
        raise HomeAssistantError("Not the expected Picksmart dynamic hardware configuration")
    pins = struct.unpack_from("<10H", config, 44)
    if (pins[:2] != (0x0120, 0x0202) or pins[6:10] != (0x0380, 0x0180, 0x0001, 0)
            or pins[2:6] not in PROFILES.values()):
        raise HomeAssistantError("Unexpected EPD pinout; refusing to change hardware configuration")
    result = bytearray(config)
    struct.pack_into("<4H", result, 48, *PROFILES[panel])
    return bytes(result)


async def async_setup(hass, config):
    """Retain optional legacy YAML setup."""
    if DOMAIN in config:
        hass.data.setdefault(DOMAIN, {})["yaml_enabled"] = True
        _register_action(hass)
    return True


async def async_setup_entry(hass, entry):
    """Enable the service from the UI."""
    _register_action(hass)
    return True


async def async_unload_entry(hass, entry):
    """Remove the action when the UI entry is removed."""
    if not hass.data.get(DOMAIN, {}).get("yaml_enabled"):
        hass.services.async_remove(DOMAIN, "panel")
    return True


def _register_action(hass):
    if hass.services.has_service(DOMAIN, "panel"):
        return True
    lock = asyncio.Lock()

    async def panel_service(call):
        address = call.data["address"].upper()
        panel = call.data["panel"]
        async with lock:
            device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
            if device is None:
                raise HomeAssistantError(f"No connectable Bluetooth device found for {address}")
            client = None
            try:
                client = await establish_connection(BleakClientWithServiceCache, device, address, max_attempts=2)
                queue = asyncio.Queue()

                def notification(_sender, data):
                    data = bytes(data)
                    _LOGGER.debug("Picksmart RX %s", data.hex())
                    queue.put_nowait(data)

                await client.start_notify(CHAR, notification)

                async def exchange(command, prefixes, timeout):
                    while not queue.empty():
                        queue.get_nowait()
                    await client.write_gatt_char(CHAR, command, response=False)
                    async with asyncio.timeout(timeout):
                        while True:
                            packet = await queue.get()
                            if packet[:2] in prefixes:
                                return packet

                reply = await exchange(b"\x00\x11", (b"\x00\xcd", b"\xff\xff"), 15)
                if reply[:2] != b"\x00\xcd":
                    raise HomeAssistantError(f"Config read rejected: {reply.hex()}")
                current = reply[2:]
                result = {"address": address, "panel": panel, "before": describe(current),
                          "config_hex": current.hex()}
                if panel != "read":
                    updated = select_profile(current, panel)
                    result["requested"] = describe(updated)
                    try:
                        ack = await exchange(b"\x00\x0f" + updated,
                                             (b"\x00\xce", b"\x00\xcf", b"\xff\xff"), 45)
                        result["reply"] = ack.hex().upper()
                        result["acknowledged"] = ack[:2] == b"\x00\xce"
                    except TimeoutError:
                        result["reply"] = "No matching notification within 45 seconds; do not assume success"
                        result["acknowledged"] = False
                _LOGGER.warning("Picksmart test result: %s", result)
                return result
            except HomeAssistantError:
                raise
            except Exception as exc:
                raise HomeAssistantError(f"Picksmart BLE test failed: {exc}") from exc
            finally:
                if client is not None and client.is_connected:
                    try:
                        await client.disconnect()
                    except Exception:
                        _LOGGER.exception("Picksmart disconnect failed")

    hass.services.async_register(DOMAIN, "panel", panel_service, schema=SERVICE_SCHEMA,
                                 supports_response=SupportsResponse.ONLY)
    return True
