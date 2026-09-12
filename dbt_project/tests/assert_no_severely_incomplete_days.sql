-- Custom test: fail if any (region, day) has more than 20% missing hourly
-- readings. A handful of missing readings is normal sensor noise; 20%+
-- suggests an ingestion problem worth investigating before trusting the
-- aggregates for that day. This is business logic that a generic
-- not_null/unique test can't express -- it belongs in a singular test.
--
-- dbt convention: a singular test "fails" if this query returns any rows.

select
    reading_date,
    region_key,
    demand_period,
    pct_missing_readings
from {{ ref('fct_daily_regional_demand') }}
where pct_missing_readings > 20
