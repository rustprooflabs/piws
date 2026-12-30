"""PiWS MQTT interface.
"""
import json
import logging
import time

import paho.mqtt.client as mqtt


logger = logging.getLogger(__name__)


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
            logger.error('MQTT connection failed: %s', reason_code)
            return

        logger.info('Connected to MQTT broker')

        # Subscribe for Home Assistant restart notifications.
        client.subscribe('homeassistant/status')

        self._publish_discovery()
        self._publish_availability('online')

    def _on_disconnect(
        self, client, userdata, disconnect_flags, reason_code, properties
    ):
        logger.warning('Disconnected from MQTT broker: %s', reason_code)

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

            payload = {
                'name': config['name'],
                'unique_id': f'{self.device_id}_{key}',
                'state_topic': self.state_topic,
                'value_template': f'{{{{ value_json.{key} }}}}',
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
                f'{self.device_id}/{key}/config'
            )

            self.client.publish(
                topic,
                payload=json.dumps(payload),
                qos=1,
                retain=True,
            )

    def publish(self, readings):
        """Publish a dictionary of sensor readings."""

        if not self.client.is_connected():
            logger.warning('MQTT disconnected; readings not published')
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
                logger.info('Home Assistant restarted; publishing discovery')
                self._publish_discovery()

