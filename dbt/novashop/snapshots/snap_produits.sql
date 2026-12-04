{% snapshot snap_produits %}
{{
    config(
        schema='snapshots',
        unique_key='produit_id',
        strategy='check',
        check_cols=['libelle', 'categorie_id', 'prix'],
        pre_hook="SET ROLE engineer"
    )
}}
select * from {{ source('staging', 'produits') }}
{% endsnapshot %}