select
    snapshot.dbt_scd_id as produit_sk,
    snapshot.produit_id,
    snapshot.libelle,
    snapshot.categorie_id,
    snapshot.prix,
    snapshot.dbt_valid_from as date_debut,
    snapshot.dbt_valid_to as date_fin,
    snapshot.dbt_valid_to is null as est_courant
from {{ ref('snap_produits') }} as snapshot
inner join {{ ref('dim_categorie') }} as categorie
    on categorie.categorie_id = snapshot.categorie_id
