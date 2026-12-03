{% snapshot snap_clients %}
{{
    config(
        schema='snapshots',
        unique_key='client_id',
        strategy='check',
        check_cols=['nom', 'prenom', 'email', 'telephone', 'adresse',
                    'ville', 'code_postal', 'date_naissance']
    )
}}
select * from {{ source('staging', 'clients') }}
{% endsnapshot %}