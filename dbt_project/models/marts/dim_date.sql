-- One row per local day. hours_in_day is 23 or 25 on the DST switch days.

with days as (

    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="'" ~ var('first_day') ~ "'::date",
        end_date="'" ~ var('last_day') ~ "'::date + 1"
    ) }}

)

select
    date_day::date                                              as date_day,
    extract(year from date_day)::int                            as year,
    extract(month from date_day)::int                           as month,
    extract(isodow from date_day)::int                          as iso_weekday,
    extract(isodow from date_day) >= 6                          as is_weekend,
    (extract(epoch from
        ((date_day::date + 1)::timestamp at time zone 'Europe/Rome')
      - (date_day::date::timestamp at time zone 'Europe/Rome')) / 3600)::int
                                                                as hours_in_day
from days
