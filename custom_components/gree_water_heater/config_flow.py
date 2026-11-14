"""Select an existing native Gree entity without duplicating credentials."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector, entity_registry as er

DOMAIN = 'gree_water_heater'

class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input:
            entity = er.async_get(self.hass).async_get(user_input['source_entity'])
            if entity and entity.platform == 'gree':
                await self.async_set_unique_id(entity.unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title='格力空气能热水器', data=user_input)
            errors['base'] = 'invalid_source'
        return self.async_show_form(step_id='user', errors=errors, data_schema=vol.Schema({
            vol.Required('source_entity'): selector.EntitySelector(
                selector.EntitySelectorConfig(domain='climate', integration='gree'))}))
