{{
    config(
        materialized='incremental',
        unique_key='vente_id'
    )
}}

select
    v.vente_id,
    d.date_id,
    c.client_sk,
    p.produit_sk,
    v.quantite,
    v.montant
from {{ source('staging', 'ventes') }} as v
inner join {{ ref('dim_date') }} as d
    on d.date_day = v.date_vente::date
inner join {{ ref('dim_client') }} as c
    on c.client_id = v.client_id
    and c.est_courant
inner join {{ ref('dim_produit') }} as p
    on p.produit_id = v.produit_id
    and p.est_courant
{% if is_incremental() %}
where not exists (
    select 1
    from {{ this }} as existing
    where existing.vente_id = v.vente_id
)
{% endif %}
