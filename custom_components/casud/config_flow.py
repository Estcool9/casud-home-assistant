import voluptuous as vol
from homeassistant import config_entries
class CasudFlow(config_entries.ConfigFlow,domain="casud"):
    VERSION=1
    async def async_step_user(self,user_input=None):
        if user_input is not None:
            sector=user_input["sector"].strip()
            await self.async_set_unique_id(sector)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="CASUD "+sector,data={"sector":sector})
        return self.async_show_form(step_id="user",data_schema=vol.Schema({vol.Required("sector"):str}))
