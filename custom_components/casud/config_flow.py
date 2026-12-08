import json
from pathlib import Path
import voluptuous as vol
from homeassistant import config_entries
from .model import validate


class CasudFlow(config_entries.ConfigFlow, domain="casud"):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            sector = user_input["sector"].strip()
            def check():
                p = Path(self.hass.config.path("casud_data", "schedule.json"))
                return bool(validate(json.loads(p.read_text()), sector)["years"])
            try:
                if not await self.hass.async_add_executor_job(check):
                    raise ValueError("empty")
            except Exception:
                errors["base"] = "no_data"
            else:
                await self.async_set_unique_id(sector)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="CASUD " + sector, data={"sector": sector})
        return self.async_show_form(step_id="user",
                                    data_schema=vol.Schema({vol.Required("sector"): str}), errors=errors)

    async def async_step_import(self, user_input):
        return await self.async_step_user(user_input)

