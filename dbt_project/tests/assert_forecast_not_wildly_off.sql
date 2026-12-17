-- Hours where the day-ahead forecast is off by more than half the load are
-- usually bad data, not bad forecasting. Warn so they get looked at.
{{ config(severity='warn') }}

select ts_utc, zone_code, load_mw, load_forecast_mw
from {{ ref('fct_zone_hourly') }}
where abs(forecast_error_mw) > 0.5 * load_mw
