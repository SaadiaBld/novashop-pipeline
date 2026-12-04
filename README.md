Brief – La chaîne de données de NovaShop

1. Le contexte
NovaShop est un e-commerce fictif. Régulièrement, des fichiers CSV arrivent : clients, catégories, produits, puis
ventes. Votre équipe doit en faire une chaîne de données complète et la faire vivre.
Ce qui est attendu, dans l’ensemble :
1.
Charger et transformer les fichiers avec un ETL simple en Python (ou PySpark), d’abord dans une base
de production (OLTP), puis dans une base d’analyse (OLAP).
2.
Modéliser l’entrepôt pour que les analyses soient simples et que les changements de la source soient
absorbés.
3.
Historiser : quand un client déménage ou qu’un produit change de catégorie, l’ancienne valeur reste
consultable dans l’OLAP (dbt snapshot).
4.
Automatiser et surveiller : la chaîne est planifiée (Airflow), chaque étape est journalisée, et une erreur
déclenche une alerte Slack qui nomme le pipeline et l’étape en cause.
5.
Exploiter le service : accès par rôles, sauvegardes planifiées, RGPD, indicateurs de service, maintenance,
documentation.
Contrainte : les deux bases sont des bases PostgreSQL (Docker ou installation locale, au choix de l’équipe).

2. Les données
Les fichiers arrivent par lots. Chaque lot contient l’état complet de chaque fichier, pas seulement les nouveautés.
Format : CSV, UTF-8, séparateur virgule, une ligne d’en-tête.
FichierColonnes
categories.csvcategorie_id, libelle, updated_at
clients.csv
produits.csv
ventes.csv (à partir du
lot 2)
client_id, nom, prenom, email, telephone, adresse, ville, code_postal,
date_naissance, updated_at
produit_id, libelle, categorie_id, prix, updated_at
vente_id, date_vente, client_id, produit_id, quantite, montant
updated_at est la date de dernière modification d’une ligne dans la source. Elle est conservée telle quelle
comme colonne source. L’historisation, elle, repose sur la comparaison des valeurs par dbt (voir section 6).

3. La base de production (OLTP)
Une base PostgreSQL avec les quatre tables : clients, categ# Transformations attendues dans l’ETL 1 (CSV vers OLTP)

## Clients

| Constat dans les données | Lot(s) | Transformation attendue |
| --- | --- | --- |
| Téléphone vide | 1, 2 | Remplacer la chaîne vide par `NULL`. Ne pas rejeter la ligne. |
| E-mails en majuscules | 1, 2 | Convertir l’e-mail en minuscules, puis rejeter les adresses au format invalide. |
| `code_postal` commençant par 0 (ex. `06000`) | 1, 2 | Lire le code postal comme un texte de 5 caractères afin de préserver le zéro initial. Rejeter les valeurs invalides. |
| Doublons de `client_id` | 1, 2 | Garder la ligne dont `updated_at` est le plus récent et rejeter les autres occurrences. |
| Casse et espaces irréguliers dans les noms | 1, 2 | Retirer les espaces superflus, mettre le nom en majuscules et le prénom avec une initiale majuscule. |
| Types des colonnes | 1, 2 | Convertir `date_naissance` en date et `updated_at` en timestamp. |
| Adresses et noms corrigés, nouveaux clients | 1, 2 | Mettre à jour les clients existants et insérer les nouveaux, en conservant le `updated_at` fourni dans le fichier. Cas de test : 40 adresses changées, 5 noms corrigés et 50 nouveaux clients. |

## Traçabilité

| Lot(s) | Transformation attendue |
| --- | --- |
| 1, 2 | Ajouter `date_traitement`, contenant la date et l’heure réelles du traitement. Utiliser `current_timestamp()` avec Spark ou `datetime.now()` avec pandas. Cette colonne indique le lot dans lequel chaque ligne est entrée. |

## Catégories

| Constat dans les données | Lot(s) | Transformation attendue |
| --- | --- | --- |
| Libellé renommé ou nouvelle catégorie | 2 | Mettre à jour la catégorie existante ou insérer la nouvelle. Nettoyer le libellé et rejeter une valeur vide. |

## Produits

| Constat dans les données | Lot(s) | Transformation attendue |
| --- | --- | --- |
| Prix à contrôler | 1, 2 | Convertir le prix en décimal à 2 chiffres après la virgule et vérifier qu’il est strictement positif. |
| Clé étrangère vers les catégories | 1, 2 | Rejeter un produit dont la catégorie n’existe pas. |
| Produits modifiés ou nouveaux | 2 | Mettre à jour les produits existants et insérer les nouveaux, en conservant le `updated_at` fourni dans le fichier. Cas de test : 10 produits recatégorisés et 5 nouveaux produits. |

## Ventes

| Constat dans les données | Lot(s) | Transformation attendue |
| --- | --- | --- |
| Nouvelle source de données | 2 | Charger les ventes après validation. `client_id` et `produit_id` doivent exister; `quantite` doit être un entier supérieur à 0; la date doit être valide et ne pas être dans le futur. |
| Cohérence du montant | 2 | Vérifier que `montant = quantite × prix`, avec une tolérance de 0,01. Rejeter la vente si le montant est incohérent. |
| Relance de la chaîne | 2 | Insérer les ventes uniquement. Si une vente existe déjà, l’ignorer avec `ON CONFLICT DO NOTHING`. |

## Règles communes

- Écrire chaque ligne rejetée à part avec son motif et l’inclure dans `lignes_rejetees` du journal.
- Un doublon ou une valeur manquante ne doit jamais faire échouer le chargement.


5. L’entrepôt (OLAP)
Schéma en flocon : une table de faits fct_ventes (une ligne = une vente), reliée aux dimensions dim_client,
dim_produit et dim_date. La catégorie est détachée dans dim_categorie, rattachée à dim_produit.
Variations des dimensions.
DimensionType de variationPourquoi
dim_produittype 2on garde l’ancien prix et l’ancienne catégorie
dim_client
type 2 (nouvelle ligne par version)
dim_categorie type 1 (écrasement)
dim_date
aucune
on garde l’ancienne adresse d’un client qui déménage
un libellé corrigé remplace l’ancien, pas besoin d’historique
calendrier fixe
6. Transformations attendues dans l’ETL 2 (OLTP vers
OLAP)
Objet OLAP
snap_clients
Source
clients
Transformation attendue
snapshot dbt, stratégie check sur les colonnes métier (adresse, ville, etc., sans
date_traitement), clé client_id : dbt compare les valeurs et crée une version
seulement si quelque chose a changéObjet OLAPSourceTransformation attendue
dim_clientsnap_clientsdim_produitUne ligne par version du client, avec sa date de début, sa date de fin, un indicateur
de version courante et un identifiant propre a chaque version (client_sk)
snap_produits même logique identifiant de version produit_sk
snap_produits produits
même principe, clé produit_id : un changement de prix ou de catégorie crée une
version
dim_categorie categoriesdim_datecalculéecopie simple, sans historique
fct_ventesventesdate_id calculé depuis date_vente ; chaque vente est reliée à la version courante
et du produit ; insertion incrémentale

Les modèles dbt des dimensions et de la table de faits sont dans `dbt/novashop/models/marts/`.
Le calendrier `dim_date` couvre actuellement la période du 1er janvier 2024 au 31 décembre 2030.
Après le chargement OLTP et la copie vers staging, construisez les snapshots, les modèles et leurs tests avec :

```bash
uv run dbt build --project-dir dbt/novashop --profiles-dir ~/.dbt --select +fct_ventes
```

### Accès PostgreSQL

Les scripts `sql/oltp/02_roles.sql` et `sql/olap/02_roles.sql` créent les rôles
de groupe `engineer` et `analyst` et sont montés comme scripts d'initialisation
Docker. `engineer` est créé sur les deux bases ; `analyst` uniquement sur l'OLAP.
Le compte connecté pour lancer les traitements doit être membre du rôle
`engineer`. Ajoutez les comptes nominatifs après le démarrage, par exemple :

```sql
CREATE ROLE prenom_nom LOGIN INHERIT;
GRANT engineer TO prenom_nom;
```

Sur l'OLAP, rattachez de la même façon les comptes analystes au rôle `analyst`.
Définissez leur mot de passe avec `\password prenom_nom` dans `psql` afin de ne
pas l'inscrire dans un script. Les scripts Docker ne sont exécutés qu'à la
création des volumes ; pour des volumes déjà initialisés, exécutez les scripts
avec un compte administrateur sur chaque instance PostgreSQL.