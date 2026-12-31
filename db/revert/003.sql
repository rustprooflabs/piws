-- Revert PiWS:003 from pg

BEGIN;


DROP VIEW piws.observation_timeframe_aggregates;

-- Function was broken before this, recreating something to avoid failures but
-- not attempting to recreate this functionality here...
CREATE OR REPLACE FUNCTION piws.api_json()
 RETURNS TABLE(observation_data json)
 LANGUAGE sql
 SECURITY DEFINER ROWS 25
 SET search_path TO 'piws, pg_temp'
AS $function$

    WITH d AS (
        SELECT 1
        )
    SELECT row_to_json(d)
        FROM d

$function$
;

COMMIT;
