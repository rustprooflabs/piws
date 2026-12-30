import time
from datetime import datetime

from piws import mqtt

# FIXME: Query data from DB...
SENSORS = {
    'temperature': {
        'name': 'Temperature',
        'device_class': 'temperature',
        'state_class': 'measurement',
        'unit_of_measurement': '°C',
    },
    'humidity': {
        'name': 'Humidity',
        'device_class': 'humidity',
        'state_class': 'measurement',
        'unit_of_measurement': '%',
    },
    'pressure': {
        'name': 'Pressure',
        'device_class': 'pressure',
        'state_class': 'measurement',
        'unit_of_measurement': 'hPa',
    },
    'lalala': {
        'name': 'LaLalA',
        'device_class': 'timestamp',
    },
}

if __name__ == '__main__':
    ha_conn = mqtt.PiWSMQTT(
        host='homeassistant.lan',
        username='bob',
        password='dole',
        device_id='DEVraspberry_pi_sensors',
        device_name='DEV Raspberry Pi Sensor Monitor',
        sensors=SENSORS,
    )

    ha_conn.connect()
    while True:
        time.sleep(3)
        print('Connected:', ha_conn.client.is_connected())
        print('What happened?')

        ha_conn.publish({
            'temperature': 82.5,
            'humidity': 45.2,
            'pressure': 1013.2,
            'lalala': str(datetime.now())
        })

