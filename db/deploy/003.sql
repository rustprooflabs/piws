-- Deploy PiWS:003 to pg

BEGIN;

-- Change to piws.vobservation broke this function.
DROP FUNCTION piws.api_json();

CREATE VIEW piws.observation_timeframe_aggregates AS
SELECT sensor_model_name, node_unique_id
		, lower(value_type_name) AS device_class
		, sensor_model_name || COALESCE(' - ' || node_unique_id, '') AS name
		, CASE WHEN value_unit_name = 'C' THEN '°C'
				ELSE value_unit_name
				END AS unit_of_measurement
		, 'measurement' AS state_class
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '2 minutes'::INTERVAL
			)
				AS sensor_value_avg_2min
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '5 minutes'::INTERVAL
			)
				AS sensor_value_avg_5min
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '15 minutes'::INTERVAL
			)
				AS sensor_value_avg_15min
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '30 minutes'::INTERVAL
			)
				AS sensor_value_avg_30min
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '45 minutes'::INTERVAL
			)
				AS sensor_value_avg_45min
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '1 hour'::INTERVAL
			)
				AS sensor_value_avg_1hr
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '3 hours'::INTERVAL
			)
				AS sensor_value_avg_3hr
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '6 hours'::INTERVAL
			)
				AS sensor_value_avg_6hr
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '12 hours'::INTERVAL
			)
				AS sensor_value_avg_12hr
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '24 hours'::INTERVAL
			)
				AS sensor_value_avg_24hr
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '2 days'::INTERVAL
			)
				AS sensor_value_avg_2d
		, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '3 days'::INTERVAL
			)
				AS sensor_value_avg_3d
, AVG(sensor_value) FILTER (
			WHERE observe_date >= NOW() - '7 days'::INTERVAL
			)
				AS sensor_value_avg_7d
		, MIN(o.observe_date) AS observe_date_min
		, MAX(o.observe_date) AS observe_date_max
		, COUNT(*) AS observation_count
	FROM piws.vobservation o
	WHERE
		-- Set 1 week as max timeframe for data returned
		o.observe_date >= NOW() - '7 days'::INTERVAL
		-- Testing - Filter for single node
		--AND node_unique_id = '28FF2FD0A117053E'
	GROUP BY sensor_model_name, node_unique_id, value_type_name, value_unit_name
	ORDER BY sensor_model_name, node_unique_id, value_type_name, value_unit_name
;


COMMIT;
