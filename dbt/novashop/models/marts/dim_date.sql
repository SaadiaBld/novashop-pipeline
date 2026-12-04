with calendar as (
    select date_day::date as date_day
    from generate_series(
        date '2024-01-01',
        date '2030-12-31',
        interval '1 day'
    ) as dates(date_day)
)

select
    to_char(date_day, 'YYYYMMDD')::integer as date_id,
    date_day,
    extract(year from date_day)::integer as annee,
    extract(quarter from date_day)::integer as trimestre,
    extract(month from date_day)::integer as mois,
    extract(day from date_day)::integer as jour,
    extract(isodow from date_day)::integer as jour_semaine,
    extract(doy from date_day)::integer as jour_annee,
    extract(isodow from date_day) in (6, 7) as est_weekend
from calendar
