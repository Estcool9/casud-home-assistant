"""Search the official street directory and confirm the exact road segment."""
from urllib.parse import quote
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.network import NoURLAvailableError, get_url
from .const import DOMAIN, KINDS_EN, KINDS_FR, options
from .engine.source import COMMUNES, search_addresses


def select(values, multiple=False):
    return selector.SelectSelector(selector.SelectSelectorConfig(
        options=values, multiple=multiple, mode=selector.SelectSelectorMode.DROPDOWN))


class CasudFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self._matches = []
        self._query = ""
        self._reconfigure = False

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            self._query = user_input["query"].strip()
            if len(self._query) < 3 or len(self._query) > 120:
                errors["query"] = "invalid_query"
            else:
                try:
                    self._matches = await self.hass.async_add_executor_job(
                        search_addresses, self._query, user_input["commune"])
                except Exception:
                    errors["base"] = "cannot_connect"
                else:
                    if self._matches:
                        return await self.async_step_address()
                    errors["base"] = "no_address"
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            vol.Required("commune"): select([{"value":k,"label":v} for k,v in COMMUNES.items()]),
            vol.Required("query"): selector.TextSelector(),
        }), errors=errors)

    async def async_step_address(self, user_input=None):
        errors = {}
        if user_input is not None:
            if user_input["address"] == "__search_again__":
                return await self.async_step_user()
            selected = next((x for x in self._matches if x["key"] == user_input["address"]), None)
            if selected:
                data = {k:selected[k] for k in ("key","street","detail","commune","sector")}
                data["query"] = self._query
                if self._reconfigure:
                    old = self._get_reconfigure_entry()
                    if old.data.get("sector") != data["sector"]:
                        return self.async_abort(reason="different_sector")
                    # An address correction in the same sector preserves the
                    # household cache and checklist. A different sector is a new entry.
                    if any(e.entry_id!=old.entry_id and e.unique_id==data["key"] for e in self.hass.config_entries.async_entries(DOMAIN)):
                        return self.async_abort(reason="already_configured")
                    if old.data.get("legacy"):data["legacy"]=True
                    return self.async_update_reload_and_abort(old, data=data,unique_id=data["key"],
                                                               title="CASUD · "+data["sector"])
                await self.async_set_unique_id(data["key"])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="CASUD · "+data["sector"], data=data)
            errors["base"] = "no_address"
        choices = [{"value":x["key"],"label":
                    f'{x["street"]} — {x["detail"] or x["commune"]} ({x["sector"]})'}
                   for x in self._matches]
        choices.append({"value":"__search_again__","label":"↩ New search / Nouvelle recherche"})
        return self.async_show_form(step_id="address",
                                    data_schema=vol.Schema({vol.Required("address"):select(choices)}),
                                    errors=errors)

    async def async_step_reconfigure(self, user_input=None):
        self._reconfigure = True
        return await self.async_step_user(user_input)

    async def async_step_import(self, user_input):
        # Keep previous sector-only installations working while migrating.
        sector = user_input["sector"].strip()
        await self.async_set_unique_id(sector)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="CASUD · "+sector,data={"sector":sector})

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return CasudOptions()


class CasudOptions(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        opts = options(self.config_entry)
        runtime = getattr(self.config_entry,"runtime_data",None)
        language = self.hass.config.language.split("-")[0]
        names = KINDS_FR if language=="fr" else KINDS_EN
        services = self.hass.services.async_services().get("notify", {})
        targets = sorted(set(k for k in services if k.startswith("mobile_app_")) | set(opts["targets"]))
        link = "—"
        if opts["ics_enabled"] and runtime and runtime.token:
            try:
                base = get_url(self.hass, require_ssl=True, allow_internal=False, allow_ip=False)
            except NoURLAvailableError:
                pass
            else:
                url = base.rstrip("/")+"/api/casud/ical/"+runtime.token+".ics"
                google = "https://calendar.google.com/calendar/u/0/r?cid="+quote(url,safe="")
                link = f"[Google Calendar]({google}) · [ICS]({url})"
        return self.async_show_form(step_id="init",data_schema=vol.Schema({
            vol.Required("types",default=opts["types"]):select([{"value":k,"label":v} for k,v in names.items()],True),
            vol.Required("reminders",default=opts["reminders"]):selector.BooleanSelector(),
            vol.Required("evening",default=opts["evening"]):selector.TimeSelector(),
            vol.Required("morning",default=opts["morning"]):selector.TimeSelector(),
            vol.Optional("targets",default=opts["targets"]):select(targets,True),
            vol.Required("skip_completed",default=opts["skip_completed"]):selector.BooleanSelector(),
            vol.Required("ics_enabled",default=opts["ics_enabled"]):selector.BooleanSelector(),
            vol.Required("ics_completion",default=opts["ics_completion"]):selector.BooleanSelector(),
        }),description_placeholders={"calendar_link":link})

