"""A water heater entity without fictitious AC modes or fan controls."""
from homeassistant.components.water_heater import WaterHeaterEntity, WaterHeaterEntityFeature, STATE_HEAT_PUMP, STATE_OFF
from homeassistant.const import UnitOfTemperature, ATTR_TEMPERATURE
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers import entity_registry as er, device_registry as dr
from .protocol import temperature_command

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([GreeWaterHeater(entry.runtime_data)])

class GreeWaterHeater(CoordinatorEntity, WaterHeaterEntity):
    _attr_has_entity_name = True
    _attr_name = '热水器'
    _attr_icon = 'mdi:water-boiler'
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = 40
    _attr_max_temp = 60
    _attr_target_temperature_step = 1
    _attr_supported_features = WaterHeaterEntityFeature.TARGET_TEMPERATURE | WaterHeaterEntityFeature.ON_OFF

    def __init__(self, coordinator):
        super().__init__(coordinator)
        source = er.async_get(coordinator.hass).async_get(coordinator.entry.data['source_entity'])
        device = dr.async_get(coordinator.hass).async_get(source.device_id)
        self._attr_unique_id = source.unique_id + '_water_heater'
        self._attr_device_info = {'identifiers': device.identifiers, 'manufacturer': 'Gree'}

    @property
    def current_temperature(self):
        return self.coordinator.data['current_temperature']

    @property
    def target_temperature(self):
        return self.coordinator.data['temperature']

    @property
    def current_operation(self):
        return STATE_HEAT_PUMP if self.coordinator.data['power'] else STATE_OFF

    @property
    def extra_state_attributes(self):
        return {key: self.coordinator.data[key] for key in ['water_level_percent', 'heating_status', 'raw_mode']}

    async def async_set_temperature(self, **kwargs):
        await self.coordinator.command(temperature_command(kwargs[ATTR_TEMPERATURE]))

    async def async_turn_on(self, **kwargs):
        await self.coordinator.command({'Pow': 1})

    async def async_turn_off(self, **kwargs):
        await self.coordinator.command({'Pow': 0})
