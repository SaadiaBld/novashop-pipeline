select v.vente_id
from {{ source('staging', 'ventes') }} as v
left join {{ ref('dim_date') }} as d
    on d.date_day = v.date_vente::date
left join {{ ref('dim_client') }} as c
    on c.client_id = v.client_id
    and c.est_courant
left join {{ ref('dim_produit') }} as p
    on p.produit_id = v.produit_id
    and p.est_courant
where d.date_id is null
    or c.client_sk is null
    or p.produit_sk is null
