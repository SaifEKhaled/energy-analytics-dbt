-- More than 20% of a day's load readings missing is a gap worth stopping for.

select reading_date, zone_code, sum(missing_load_hours) as missing, sum(total_hours) as hours
from {{ ref('fct_zone_daily') }}
group by 1, 2
having sum(missing_load_hours)::numeric / sum(total_hours) > 0.2
