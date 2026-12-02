CREATE SCHEMA IF NOT EXISTS staging;    -- copie brute de l'OLTP
CREATE SCHEMA IF NOT EXISTS snapshots;  -- historique dbt
CREATE SCHEMA IF NOT EXISTS marts;      -- dim_* et fct_ventes