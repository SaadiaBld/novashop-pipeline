# script de chargement des données dans la bdd postgres OLTP

import os
import pandas as pd
import psycopg2
from db import conn, cur
import sys

lot = sys.argv[1] if len(sys.argv) > 1 else "lot1"

os.makedirs(f'data/rejects/{lot}', exist_ok=True)

#charger les csv du lot 
categories = pd.read_csv(f'data/{lot}/categories.csv', dtype=str, keep_default_na=False) #keep_default_na=False permet de ne pas convertir les valeurs vides en NaN, on garde les chaines vides pour pouvoir les rejeter ensuite
#nb lignes lues
nb_categories = len(categories)
     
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

clean, rejected = clean_categories(categories)
rejected.to_csv(f"data/rejects/{lot}/categories.csv", index=False)
rejected_cleaning = len(rejected)

erreurs_db = [] #liste pour stocker les lignes rejetées pour cause d'erreur de bdd

# init compteur pour table journal
chargees, rejetees_db = 0, 0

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
        chargees += 1

    except (psycopg2.Error, ValueError) as e: #on capture toute erreur de bdd et erreur de conversion de type 
        print(f"Erreur de base de données pour la catégorie {row['categorie_id']}: {e}")
        conn.rollback()
        erreurs_db.append({
            "categorie_id": row["categorie_id"],
            "libelle": row["libelle"],
            "updated_at": row["updated_at"],
            "motif_rejet": f"erreur base de données: {str(e).strip()}"
        })
        rejetees_db += 1

#total lignes rejetées
rejetees = rejected_cleaning + rejetees_db

#rejets de bdd écrits dans le fichier de rejets
if erreurs_db:
    pd.DataFrame(erreurs_db).reindex(columns=rejected.columns).to_csv(
        f"data/rejects/{lot}/categories.csv", mode="a", header=False, index=False
    )

#journaliser les erreurs dans la table journal_chargement
cur.execute("""
    INSERT INTO journal_chargement (fichier, lot, lignes_lues, lignes_chargees, lignes_rejetees)
    VALUES (%s, %s, %s, %s, %s)
""", ("categories.csv", lot, nb_categories, chargees, rejetees))
conn.commit()




print(f"categories: {nb_categories} lues, {chargees} chargées , " 
      f"{rejetees} rejetées")
cur.close()
conn.close()

