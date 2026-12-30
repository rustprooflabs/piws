-- Revert PiWS:003 from pg

BEGIN;

DROP VIEW piws.observation_timeframe_aggregates;


COMMIT;
