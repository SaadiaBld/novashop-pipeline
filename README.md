# NovaShop Pipeline

## Présentation

Ce projet transforme les lots CSV d'une boutique e-commerce fictive en données
prêtes à analyser. L'ETL Python nettoie les clients, catégories, produits et
ventes, charge les données dans PostgreSQL OLTP et enregistre les lignes
rejetées. Un second traitement copie les données vers l'OLAP ; dbt y construit
les dimensions et les faits, et historise les changements de clients et de
produits avec des snapshots.

L'objectif est de conserver l'historique au lieu d'écraser les changements,
tout en offrant un modèle en étoile/flocon simple à interroger pour l'analyse.
Le dépôt contient l'ETL Python, les bases PostgreSQL Docker et les modèles dbt.
L'orchestration Airflow, les alertes Slack et les sauvegardes planifiées ne sont
pas configurées ici.

## Prérequis

- Python 3.10 ou plus récent
- [uv](https://docs.astral.sh/uv/)
- Docker avec Docker Compose

## Installation

1. Récupérez le dépôt et placez-vous à sa racine.
2. Créez un fichier `.env` (il ne doit pas être versionné) avec les paramètres
   suivants. Remplacez les valeurs d'exemple par celles de votre environnement :

   ```dotenv
   DB_HOST=localhost
   DB_NAME=novashop_db
   DB_USER=<utilisateur_oltp>
   DB_PASSWORD=<mot_de_passe_oltp>

   DB_OLAP_HOST=localhost
   DB_OLAP_NAME=novashop_olap_db
   DB_OLAP_USER=<utilisateur_olap>
   DB_OLAP_PASSWORD=<mot_de_passe_olap>
   ```

   Compose utilise `DB_USER` et `DB_OLAP_USER` comme comptes initiaux
   administrateurs. Les rôles de groupe `engineer` et `analyst` sont créés par
   [`sql/oltp/02_roles.sql`](sql/oltp/02_roles.sql) et
   [`sql/olap/02_roles.sql`](sql/olap/02_roles.sql). Après le démarrage, créez
   les comptes nominatifs avec un compte administrateur. Créez un compte
   engineer sur **chaque** instance :

   ```sql
   CREATE ROLE prenom_nom LOGIN INHERIT;
   GRANT engineer TO prenom_nom;
   ```

   Dans `psql`, définissez ensuite son mot de passe avec `\password prenom_nom`.
   Créez de la même façon les comptes analystes sur l'OLAP seulement, en leur
   attribuant `analyst`. Les utilisateurs employés par dbt et les scripts
   Python doivent pouvoir utiliser le rôle `engineer`.

   **Limite de la configuration actuelle :** les identifiants de démarrage
   Compose et ceux utilisés par l'ETL partagent les mêmes variables. Les scripts
   basculent sur `engineer` avec `SET ROLE`, mais le compte de connexion initial
   reste administrateur. Ne considérez donc pas cette configuration locale
   comme une séparation complète des comptes de service.
3. Installez les dépendances Python :

   ```bash
   uv sync
   ```

4. Démarrez les deux bases :

   ```bash
   docker compose up -d
   docker compose ps
   ```

   Les scripts d'initialisation Docker ne s'exécutent qu'à la création des
   volumes. Sur des bases déjà initialisées, appliquez les scripts de rôles
   manuellement avec un compte administrateur.
5. Créez `~/.dbt/profiles.yml` avec un profil nommé `novashop` pointant vers
   l'OLAP. Par exemple, remplacez les identifiants ci-dessous par un compte
   membre de `engineer` :

   ```yaml
   novashop:
     target: dev
     outputs:
       dev:
         type: postgres
         host: localhost
         port: 5433
         user: <utilisateur_engineer_olap>
         password: <mot_de_passe>
         dbname: novashop_olap_db
         schema: marts
         threads: 4
   ```

   Protégez ce fichier avec `chmod 600 ~/.dbt/profiles.yml`. Vérifiez la
   connexion avec :

   ```bash
   uv run dbt debug --project-dir dbt/novashop --profiles-dir ~/.dbt
   ```

## Exécution du pipeline

Les CSV sont déjà disponibles dans `data/lot1/` et `data/lot2/`. Exécutez les
étapes dans cet ordre. Chaque script de chargement prend le lot en argument ;
les ventes sont présentes uniquement dans le lot 2.

```bash
# Lot 1 : charger les dimensions de référence et les clients
uv run python clean_load_categories.py lot1
uv run python clean_load_clients.py lot1
uv run python clean_load_produits.py lot1

# Copier l'OLTP vers le staging OLAP, puis construire l'entrepôt
uv run python dbt/extract_to_staging.py
uv run dbt build --project-dir dbt/novashop --profiles-dir ~/.dbt --select +fct_ventes

# Lot 2 : charger les mises à jour et les ventes
uv run python clean_load_categories.py lot2
uv run python clean_load_clients.py lot2
uv run python clean_load_produits.py lot2
uv run python clean_load_ventes.py

# Actualiser le staging et l'entrepôt pour historiser les changements du lot 2
uv run python dbt/extract_to_staging.py
uv run dbt build --project-dir dbt/novashop --profiles-dir ~/.dbt --select +fct_ventes
```

Les rejets sont écrits dans `data/rejects/<lot>/`. L'OLTP contient les tables
opérationnelles ; les modèles analytiques dbt sont dans le schéma `marts` de
l'OLAP, et les versions historiques dans `snapshots`.
