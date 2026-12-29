-- Revert PiWS:002 from pg

BEGIN;

DROP VIEW piws.vobservation;
CREATE VIEW piws.vobservation AS
SELECT o.id, o.observe_date, nm.column_name AS sensor_name,
        o.sensor_value, o.node_unique_id, o.imported
    FROM piws.observation o
    INNER JOIN sensor.node_model nm
        ON o.node_model_id = nm.id
;


COMMIT;
