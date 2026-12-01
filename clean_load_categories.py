# script de chargement des données dans la bdd postgres OLTP

import os
import dotenv
import pandas as pd
import psycopg2

# Charger les variables d'environnement depuis le fichier .env
dotenv.load_dotenv()
host = os.getenv("DB_HOST")
dbname = os.getenv("DB_NAME")
user = os.getenv("DB_USER")
password = os.getenv("DB_PASSWORD")

conn = psycopg2.connect(f"host={host} dbname={dbname} user={user} password={password}")  #chaine de connexion à la bdd, ici on ouvre une connexion à la base de données PostgreSQL en utilisant les informations d'identification stockées dans les variables d'environnement.
cur = conn.cursor() #curseur = objet qui permet d'envoyer des requetes sql et de recuperer des resultats. Il est créé à partir de la connexion à la base de données.

#charger les fichiers sql pour créer les tables
with open('sql/oltp/init_table.sql', 'r') as f:
    sql = f.read()
    cur.execute(sql)
    conn.commit()


# creer un fichier repertoriant les lignes rejectées avec les erreurs d'intégrité
if not os.path.exists('data/rejects/categories.csv'):
    os.makedirs('data/rejects', exist_ok=True)  #exist_ok=True permet de ne pas lever d'erreur FileExistsError si le répertoire existe déjà

    with open('data/rejects/categories.csv', 'w', encoding='utf-8') as f: #cree le fichier categories.csv si il n'existe pas et ecrit l'entete du fichier
            f.write('categorie_id,libelle,updated_at,motif_rejet\n')

#charger les csv du lot 
df = pd.read_csv('data/lot1/categories.csv', dtype=str, keep_default_na=False) #keep_default_na=False permet de ne pas convertir les valeurs vides en NaN, on garde les chaines vides pour pouvoir les rejeter ensuite

     
def clean_categories(df):
    data = df.copy()
    data["updated_at"] = pd.to_datetime(data["updated_at"], errors="coerce")
    data["libelle"] = data["libelle"].astype("string").str.strip()

    # Rejeter les libelles manquants ou vides
    empty_mask = data["libelle"].isna() | data["libelle"].eq("")
    rejected_empty = data.loc[empty_mask].copy()
    rejected_empty["motif_rejet"] = "libelle vide"
    valid = data.loc[~empty_mask].copy()

    # Garder la version la plus recente de chaque categorie
    valid = valid.sort_values(
        "updated_at",
        ascending=False,
        na_position="last"
    )
    duplicate_mask = valid.duplicated(
        subset=["categorie_id"],
        keep="first"
    )
    rejected_duplicates = valid.loc[duplicate_mask].copy()
    rejected_duplicates["motif_rejet"] = "categorie_id duplique"

    cleaned = valid.loc[~duplicate_mask].copy()
    rejected = pd.concat([rejected_empty, rejected_duplicates])

    rejected = rejected[
        ["categorie_id", "libelle", "updated_at", "motif_rejet"]
    ]
    

    return cleaned, rejected

clean, rejected = clean_categories(df)
rejected.to_csv("data/rejects/categories.csv", index=False)

erreurs_db = [] #liste pour stocker les lignes rejetées pour cause d'erreur de bdd

for index, row in clean.iterrows():
    updated_at = None if pd.isna(row['updated_at']) else row['updated_at']
    try: 
        cur.execute("""
        INSERT INTO categories (categorie_id, libelle, updated_at) 
        VALUES (%s, %s, %s)
        ON CONFLICT (categorie_id) DO UPDATE SET 
            libelle = EXCLUDED.libelle, 
            updated_at = EXCLUDED.updated_at
        """, (int(row['categorie_id']), row['libelle'], updated_at))
        conn.commit()
        
    except psycopg2.Error as e: #on capture toute erreur de bdd
        print(f"Erreur de base de données pour la catégorie {row['categorie_id']}: {e}")
        conn.rollback()
        erreurs_db.append({
            "categorie_id": row["categorie_id"],
            "libelle": row["libelle"],
            "updated_at": row["updated_at"],
            "motif_rejet": f"erreur base de données: {e.pgerror.strip()}"
        })

if erreurs_db:
    pd.DataFrame(erreurs_db).to_csv(
        "data/rejects/categories.csv", mode="a", header=False, index=False
    )

cur.close()
conn.close()

