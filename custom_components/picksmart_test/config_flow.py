"""Set up Picksmart BLE Panel Test from the Home Assistant UI."""
import voluptuous as vol
from homeassistant import config_entries

from . import DOMAIN


class PicksmartConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure the panel test actions once per HA instance."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")
        if user_input is not None:
            return self.async_create_entry(title="Picksmart BLE Panel Test", data={})
        return self.async_show_form(step_id="user", data_schema=vol.Schema({}))
