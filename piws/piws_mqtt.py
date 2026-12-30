"""PiWS MQTT interface.
"""
import json
import logging
import time
import re
import paho.mqtt.client as mqtt

from piws import config, db


LOGGER = config.LOGGER

SQL_PATH = config.CURR_PATH / 'sql'

def sanitize_id(value: str) -> str:
    """Sanitizes device and sensor names to use as MQTT identifiers"""
    return re.sub(r'[^a-z0-9_]+', '_', value.lower()).strip('_')


def get_sensors() -> dict[str, str]:
    """Queries database for sensors that have data in the reporting timeframe.
    """
    sql_file = SQL_PATH / 'get_sensors.sql'
    results = db.sel_multi(query=sql_file)

    sensors_dict = {sensor['name']: sensor for sensor in results}
    return sensors_dict

def get_sensor_values():
    sql_file = SQL_PATH / 'get_sensor_value_latest.sql'
    results = db.sel_multi(query=sql_file)
    sensor_values = {}
    for sensor in results:
        key = sensor['name']
        value_raw = sensor['sensor_value_avg_2min']
        try:
            value = float(value_raw)
        except TypeError:
            print(f'Value {value_raw} for key {key} cannot be converted to float. Try to pass whatever it is...')
            value = value_raw

        sensor_values[key] = value

    return sensor_values


class PiWSMQTT:
    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        device_id: str,
        device_name: str,
        sensors: dict,
        port: int=1883, # FIXME: Test the secure port (8883) and make default
        discovery_prefix: str='homeassistant',
        state_prefix: str='sensors',
    ):
        """Instantiate the MQTT service for PiWS, including discovery and publishing.
        """
        device_id = sanitize_id(device_id)
        self.device_id = device_id
        self.device_name = device_name
        self.sensors = sensors

        self.discovery_prefix = discovery_prefix
        self.state_topic = f'{state_prefix}/{device_id}/state'
        self.availability_topic = f'{state_prefix}/{device_id}/availability'

        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=device_id,
        )
        self.client.enable_logger()

        self.client.username_pw_set(username, password)

        # Automatically report offline if connection is lost.
        self.client.will_set(
            self.availability_topic,
            payload='offline',
            qos=1,
            retain=True,
        )

        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

        self.host = host
        self.port = port

    def connect(self):
        self.client.connect_async(
            self.host,
            self.port,
            keepalive=60,
        )
        self.client.loop_start()

    def disconnect(self):
        self.client.disconnect()
        self.client.loop_stop()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            LOGGER.error('MQTT connection failed: %s', reason_code)
            return

        LOGGER.info('Connected to MQTT broker')

        # Subscribe for Home Assistant restart notifications.
        client.subscribe('homeassistant/status')

        self._publish_discovery()
        self._publish_availability('online')

    def _on_disconnect(
        self, client, userdata, disconnect_flags, reason_code, properties
    ):
        LOGGER.warning('Disconnected from MQTT broker: %s', reason_code)

    def _publish_availability(self, status):
        self.client.publish(
            self.availability_topic,
            payload=status,
            qos=1,
            retain=True,
        )

    def _publish_discovery(self):
        device = {
            'identifiers': [self.device_id],
            'name': self.device_name,
            'manufacturer': 'RustProof Labs',
            'model': 'PiWS',
        }

        for key, config in self.sensors.items():
            sensor_id = sanitize_id(key)
            payload = {
                'name': config['name'],
                'unique_id': f'{self.device_id}_{sensor_id}',
                'state_topic': self.state_topic,
                'value_template': f"{{{{ value_json['{key}'] }}}}",
                'availability_topic': self.availability_topic,
                'device': device,
            }

            # Optional Home Assistant sensor attributes.
            for attribute in (
                'device_class',
                'state_class',
                'unit_of_measurement',
                'icon',
            ):
                if attribute in config:
                    payload[attribute] = config[attribute]

            topic = (
                f'{self.discovery_prefix}/sensor/'
                f'{self.device_id}/{sensor_id}/config'
            )

            result = self.client.publish(
                topic,
                payload=json.dumps(payload),
                qos=1,
                retain=True,
            )

            print(f'Publishing discovery: topic={topic} rc={result.rc}')

    def publish(self, readings):
        """Publish a dictionary of sensor readings."""

        if not self.client.is_connected():
            LOGGER.warning('MQTT disconnected; readings not published')
            return

        self.client.publish(
            self.state_topic,
            payload=json.dumps(readings),
            qos=1,
            retain=True,
        )

    def _on_message(self, client, userdata, message):
        if message.topic == 'homeassistant/status':
            if message.payload.decode() == 'online':
                LOGGER.info('Home Assistant restarted; publishing discovery')
                self._publish_discovery()


SENSORS = get_sensors()

def run():
    print(f'Creating connection to MQTT with name {config.APP_NAME}')
    ha_conn = PiWSMQTT(
        host='homeassistant.lan',
        username='bob',
        password='dole',
        device_id=config.APP_NAME,
        device_name=config.APP_NAME,
        sensors=SENSORS,
    )

    ha_conn.connect()
    while True:
        time.sleep(3)
        print('Connected:', ha_conn.client.is_connected())
        print('Publishing observation...')

        sensor_values = get_sensor_values()
        print(f'sensor values being published: {sensor_values}')
        ha_conn.publish(sensor_values)

