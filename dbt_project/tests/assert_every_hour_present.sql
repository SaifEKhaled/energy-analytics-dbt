-- Each zone must have every local hour of every day: 23 or 25 on DST days.

with counts as (

    select zone_code, local_date, count(*) as hours
    from {{ ref('fct_zone_hourly') }}
    group by 1, 2

)

select d.date_day, z.zone_code, coalesce(c.hours, 0) as hours, d.hours_in_day
from {{ ref('dim_date') }} d
cross join {{ ref('dim_zone') }} z
left join counts c on c.local_date = d.date_day and c.zone_code = z.zone_code
where coalesce(c.hours, 0) <> d.hours_in_day
