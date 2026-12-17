-- How good the TSO's day-ahead load forecast is, per zone and month.
-- Bias > 0 means the forecast was too high.

select
    date_trunc('month', local_date)::date                           as month,
    zone_code,
    count(*) filter (where load_mw > 0 and load_forecast_mw is not null)
                                                                    as hours,
    avg(abs(forecast_error_mw) / nullif(load_mw, 0)) * 100          as mape_pct,
    sum(forecast_error_mw) / nullif(sum(load_mw) filter (where forecast_error_mw is not null), 0) * 100
                                                                    as bias_pct,
    percentile_cont(0.95) within group (order by abs(forecast_error_mw))
                                                                    as p95_abs_error_mw
from {{ ref('fct_zone_hourly') }}
group by 1, 2
