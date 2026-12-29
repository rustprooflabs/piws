-- Deploy PiWS:002 to pg

BEGIN;

DROP VIEW piws.vobservation;
CREATE VIEW piws.vobservation AS
SELECT o.id AS observation_id
		, o.observe_date 
		, o.node_unique_id
		, o.node_model_id
		, snm.name AS sensor_model_name
		, snm.column_name AS sensor_column_name
		, o.sensor_value 
		, snm.value_type_id
		, svt.name AS value_type_name
		, snm.value_unit_id
		, svu.name AS value_unit_name
        , o.imported AS imported_legacy_api
	FROM piws.observation o 
	INNER JOIN sensor.node_model snm 
		ON o.node_model_id = snm.id
	INNER JOIN sensor.value_type svt 
		ON snm.value_type_id = svt.id
	INNER JOIN sensor.value_unit svu
		ON snm.value_unit_id = svu.id
;


COMMIT;
