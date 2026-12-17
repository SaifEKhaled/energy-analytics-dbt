-- Load during Italy's national lockdown (10 Mar - 3 May 2020) against the same
-- weeks of 2019, shifted by 364 days so weekdays line up.

with daily as (

    select reading_date, zone_code, sum(load_mwh) as load_mwh
    from {{ ref('fct_zone_daily') }}
    group by 1, 2

),

periods as (

    select
        zone_code,
        sum(load_mwh) filter (where reading_date between '2020-03-10' and '2020-05-03')
                                                                    as lockdown_mwh,
        sum(load_mwh) filter (where reading_date between '2019-03-12' and '2019-05-05')
                                                                    as same_weeks_2019_mwh
    from daily
    group by 1

)

select
    zone_code,
    lockdown_mwh,
    same_weeks_2019_mwh,
    (lockdown_mwh / same_weeks_2019_mwh - 1) * 100                  as change_pct
from periods

union all

select
    'IT',
    sum(lockdown_mwh),
    sum(same_weeks_2019_mwh),
    (sum(lockdown_mwh) / sum(same_weeks_2019_mwh) - 1) * 100
from periods
