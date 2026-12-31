"""MQTT interface for PiWS data.
"""
import json
import time
import re
import paho.mqtt.client as mqtt
from paho.mqtt.properties import Properties
from paho.mqtt.reasoncodes import ReasonCode
from typing import Any


from piws import config, db


LOGGER = config.LOGGER
SQL_PATH = config.CURR_PATH / 'sql'
HA_STATUS_TOPIC = 'homeassistant/status'


def sanitize_id(value: str) -> str:
    """Sanitizes device and sensor names to use as MQTT identifiers"""
    return re.sub(r'[^a-z0-9_]+', '_', value.lower()).strip('_')


def get_sensors() -> dict[str, dict]:
    """Queries database for sensors that have data in the reporting timeframe.
    """
    sql_file = SQL_PATH / 'get_sensors.sql'
    results = db.sel_multi(query=sql_file)

    sensors_dict = {}

    for sensor in results:
        # Add the aggregates columns for different aggregations returned.
        sensor['aggregates'] = {
            'current': 'Current',
            'avg_15m': '15 Minute Average',
            'avg_1h': '1 Hour Average',
            'avg_3h': '3 Hour Average',
            'avg_12h': '12 Hour Average',
            'avg_24h': '24 Hour Average'
        }

        sensors_dict[sensor['name']] = sensor

    return sensors_dict

def get_sensor_values():
    sql_file = SQL_PATH / 'get_sensor_value_latest.sql'
    results = db.sel_multi(query=sql_file)
    sensor_values = {}

    for sensor in results:
        key = sensor['name']
        values = {}

        for aggregate, value_raw in sensor.items():
            # NOTE: Need to expand this to a list if more non-value columns come from the query.
            if aggregate == 'name':
                continue

            try:
                value = float(value_raw)
            except (TypeError, ValueError):
                print(
                    f'Value {value_raw} for {key}/{aggregate} '
                    'cannot be converted to float. Passing original value.'
                )
                value = value_raw

            values[aggregate] = value

        sensor_values[key] = values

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

    def _on_connect(
            self
            , client: mqtt.Client
            , _userdata: Any
            , _flags: mqtt.ConnectFlags
            , reason_code: ReasonCode
            , _properties: Properties | None
        ):
        """Callback method for the broker's connection response.

        On success, subscribes to Home Assistant status messages, publishes
        discovery configs, and marks the device online. On failure, logs the reason.
        """
        if reason_code.is_failure:
            LOGGER.error('MQTT connection failed: %s', reason_code)
            return

        LOGGER.info('Connected to MQTT broker')

        # Subscribe for Home Assistant restart notifications.
        client.subscribe(HA_STATUS_TOPIC)

        self._publish_discovery()
        self._publish_availability('online')

    def _on_disconnect(
        self
        , _client: mqtt.Client
        , _userdata: Any
        , _disconnect_flags: mqtt.DisconnectFlags
        , reason_code: ReasonCode
        , _properties: Properties | None
    ):
        """Callback method for the broker's disconnect response.

        Logs the disconnection with the reason code.
        """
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

        for key, config_detail in self.sensors.items():
            sensor_id = sanitize_id(key)
            for aggregate_id, aggregate_name in config_detail['aggregates'].items():
                payload = {
                    'name': f"{config_detail['name']} {aggregate_name}",
                    'unique_id': f'{self.device_id}_{sensor_id}_{aggregate_id}',
                    'state_topic': self.state_topic,
                    'value_template': (
                        f"{{{{ value_json['{key}']['{aggregate_id}'] }}}}"
                    ),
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
                    if attribute in config_detail:
                        payload[attribute] = config_detail[attribute]

                topic = (
                    f'{self.discovery_prefix}/sensor/'
                    f'{self.device_id}/{sensor_id}_{aggregate_id}/config'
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
        if message.topic == HA_STATUS_TOPIC:
            if message.payload.decode() == 'online':
                LOGGER.info('Home Assistant restarted; publishing discovery')
                self._publish_discovery()


def run():
    """Entry to point run the PiWS MQTT service.
    """
    msg = f'Creating connection to MQTT with name {config.APP_NAME}'
    print(msg)
    LOGGER.info(msg)

    if config.MQTT_USERNAME == '':
        msg = 'MQTT connection details are not properly defined. '
        msg += 'Ensure the env vars MQTT_HOST, MQTT_USERNAME, MQTT_PASSWORD '
        msg += ' are set.'
        LOGGER.error(msg)
        raise ValueError(msg)

    sensors = get_sensors()

    mqtt_conn = PiWSMQTT(
        host=config.MQTT_HOST,
        username=config.MQTT_USERNAME,
        password=config.MQTT_PASSWORD,
        device_id=config.APP_NAME,
        device_name=config.APP_NAME,
        sensors=sensors,
    )

    mqtt_conn.connect()
    sleep_s = 60

    while True:
        print('Connected:', mqtt_conn.client.is_connected())
        print('Publishing observation...')

        sensor_values = get_sensor_values()
        print(f'sensor values being published: {sensor_values}')
        mqtt_conn.publish(sensor_values)
        time.sleep(sleep_s)
