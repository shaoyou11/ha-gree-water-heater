"""Hot-water adapter on the existing native Gree transport."""
from datetime import timedelta
import asyncio
import logging
from greeclimate.network import Response
from homeassistant.helpers import entity_registry as er, device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .protocol import FIELDS, decode

DOMAIN = 'gree_water_heater'
_LOGGER = logging.getLogger(__name__)

class WaterCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(seconds=30))
        self.entry = entry

    def connection(self):
        entity = er.async_get(self.hass).async_get(self.entry.data['source_entity'])
        if not entity:
            raise UpdateFailed('Native Gree source entity is missing')
        source = self.hass.config_entries.async_get_entry(entity.config_entry_id)
        runtime = getattr(source, 'runtime_data', None)
        registered = dr.async_get(self.hass).async_get(entity.device_id)
        macs = {v.replace(':', '').lower() for domain, v in registered.identifiers if domain == 'gree'}
        device = next((c.device for c in getattr(runtime, 'coordinators', [])
                       if c.device.device_info.mac.replace(':', '').lower() in macs), None)
        if not device:
            raise UpdateFailed('Native Gree device is not discovered')
        for recovery in self.hass.config_entries.async_entries('gree_startup_recovery'):
            watchdog = getattr(getattr(recovery, 'runtime_data', None), 'watchdog', None)
            observer = watchdog.observers.get(id(device)) if watchdog else None
            if observer and observer.guard and not observer.guard.closed:
                return device, observer.guard
        raise UpdateFailed('Verified Gree connection is not ready')

    async def query_locked(self, device):
        future = asyncio.get_running_loop().create_future()
        def received(values):
            if all(k in values for k in FIELDS) and not future.done():
                try:
                    future.set_result(decode(values))
                except ValueError as exc:
                    future.set_exception(exc)
        device.add_handler(Response.DATA, received)
        try:
            await device.send(device.create_status_message(device.device_info, *FIELDS))
            async with asyncio.timeout(8):
                return await future
        finally:
            device.remove_handler(Response.DATA, received)

    async def _async_update_data(self):
        try:
            device, guard = self.connection()
            async with asyncio.timeout(35):
                async with guard.query_lock:
                    await guard.ensure_bound()
                    try:
                        return await self.query_locked(device)
                    except TimeoutError:
                        now = asyncio.get_running_loop().time()
                        if now < getattr(self, "_next_status_retry", 0):
                            raise
                        self._next_status_retry = now + 180
                # Release shared lock while waiting. Never retry a control command.
                await asyncio.sleep(2)
                device, guard = self.connection()
                async with guard.query_lock:
                    await guard.ensure_bound()
                    return await self.query_locked(device)
        except Exception as exc:
            raise UpdateFailed('No verified hot-water status response') from exc

    async def command(self, values):
        device, guard = self.connection()
        # Reuse native serialization; command acknowledgements never become state.
        async with asyncio.timeout(35):
            async with guard.query_lock:
                await guard.ensure_bound()
                expected = dict(values)
                await device.send(device.create_command_message(device.device_info, **expected))
                for _ in range(3):
                    await asyncio.sleep(0.5)
                    state = await self.query_locked(device)
                    matched = (('Pow' not in values or state['power'] == bool(values['Pow']))
                               and ('SetTemInt' not in values or state['temperature'] == values['SetTemInt']))
                    if matched:
                        self.async_set_updated_data(state)
                        return
                raise UpdateFailed('Water heater did not confirm the requested setting')

async def async_setup_entry(hass, entry):
    coordinator = WaterCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, ['water_heater'])
    return True

async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, ['water_heater'])
