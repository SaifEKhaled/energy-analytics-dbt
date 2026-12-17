select
    zone_code::text         as zone_code,
    zone_name::text         as zone_name,
    regions::text           as regions,
    is_island::boolean      as is_island
from {{ ref('zones') }}
