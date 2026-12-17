-- The six zones should add up to the national load. Off by more than 1% means
-- one of the series is wrong. The source has a few such hours, so warn on any
-- and fail only if there are many.
{{ config(severity='error', warn_if='>0', error_if='>100') }}

with zones as (

    select ts_utc, sum(load_mw) as zones_mw, count(load_mw) as zones_reporting
    from {{ ref('stg_opsd__hourly') }}
    where area <> 'IT'
    group by 1

),

national as (

    select ts_utc, load_mw as national_mw
    from {{ ref('stg_opsd__hourly') }}
    where area = 'IT'

)

select n.ts_utc, n.national_mw, z.zones_mw,
       abs(z.zones_mw - n.national_mw) / n.national_mw * 100 as diff_pct
from national n
join zones z using (ts_utc)
where z.zones_reporting = 6
  and abs(z.zones_mw - n.national_mw) / n.national_mw > 0.01
