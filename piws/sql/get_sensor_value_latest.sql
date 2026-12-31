SELECT name
    , sensor_value_avg_2min AS current
    , sensor_value_avg_15min AS avg_15m
    , sensor_value_avg_1hr AS avg_1h
    , sensor_value_avg_3hr AS avg_3h
    , sensor_value_avg_12hr AS avg_12h
    , sensor_value_avg_24hr AS avg_24h
FROM observation_timeframe_aggregates
;