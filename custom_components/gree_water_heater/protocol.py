"""Verified hot-water fields, separate from Gree air-conditioner properties."""
import math

FIELDS = ('Pow', 'WatTmp', 'SetTemInt', 'SetTemDec', 'Wmod', 'Wstate', 'Watpercent')

def decode(values):
    if any(key not in values for key in FIELDS):
        raise ValueError('Incomplete water heater status')
    if any(isinstance(values[key], bool) or not isinstance(values[key], (int, float))
           or not math.isfinite(values[key]) for key in FIELDS):
        raise ValueError('Invalid water heater status')
    current = values['WatTmp'] - 100
    target = values['SetTemInt'] + values['SetTemDec'] / 10
    level = values['Watpercent'] - 100
    if values['Pow'] not in (0, 1) or not 0 <= current <= 95 or not 0 <= level <= 100:
        raise ValueError('Water heater status outside valid range')
    if not 40 <= target <= 80 or not 0 <= values['SetTemDec'] <= 9:
        raise ValueError('Invalid target temperature')
    return {'power': bool(values['Pow']), 'current_temperature': current,
            'temperature': target, 'water_level_percent': level,
            'raw_mode': values['Wmod'], 'heating_status':
            'heating' if values['Wstate'] == 1 else 'keep_warm'}

def temperature_command(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('Temperature must be a finite number')
    # Restrict writes to the common domestic range until model limits are verified.
    if not 40 <= value <= 60 or int(value) != value:
        raise ValueError('Supported setpoint is 40-60 C, in whole degrees')
    return {'SetTemInt': int(value), 'SetTemDec': 0}
