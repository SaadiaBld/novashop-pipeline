# script de chargement des données dans la bdd postgres OLTP

import datetime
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

conn = psycopg2.connect(f"host={host} dbname={dbname} user={user} password={password}")
cur = conn.cursor()

#charger les fichiers sql pour créer les tables
with open('sql/oltp/init_table.sql', 'r') as f:
    sql = f.read()
    cur.execute(sql)
    conn.commit()


# creer un fichier repertoriant les lignes rejectées avec les erreurs d'intégrité
if not os.path.exists('data/rejects/categories.csv'):
    os.makedirs('data/rejects')

    with open('data/rejects/categories.csv', 'w', encoding='utf-8') as f:
            f.write('categorie_id,libelle,updated_at,motif_rejet\n')

#charger les csv du lot 
df = pd.read_csv('data/lot1/categories.csv')

# creer un df qui regroupe les lignes rejectees
rejectdf = pd.DataFrame(columns=['categorie_id', 'libelle', 'updated_at', 'motif_rejet'])

     
def clean_data(df):
    # Supprimer les doublons
    duplicates = df.duplicated(subset=['categorie_id'])
    if duplicates.any():
        with open('data/rejected_lines.csv', 'w') as f:
                f.write(duplicates.to_csv(index=False, header=False))

    # Supprimer les doublons
    df = df.drop_duplicates(subset=['categorie_id'])
    
    # Supprimer les lignes avec des valeurs manquantes dans les colonnes critiques
    df['libelle'] = df['libelle'].astype(str).str.strip()
    df.loc[df["libelle"] == "", "libelle"] = pd.NA
    null_columns = df[['categorie_id', 'libelle']].isnull()

    if null_columns.any():
        lignes = df.loc[null_columns, ["categorie_id", "libelle", "updated_at"]].copy()
        lignes["motif_rejet"] = 'LIBELLE VIDE'
        lignes.to_csv("data/rejects/categories.csv", mode="a", index=False, header=False)

        print(f"Lignes avec des valeurs manquantes : {df[null_columns]}")
        with open('data/rejects/categories.csv', 'a') as f:
                f.write(df[null_columns].to_csv(index=False, header=False))

    #suppeimr les lignes avec des valeurs manquantes dans les colonnes critiques
    df = df.dropna(subset=['categorie_id', 'libelle'])

    #supprimer les lignes vides du df avant insertion
    df = df[~null_columns]
    
    # Convertir les types de données si nécessaire
    df['categorie_id'] = df['categorie_id'].astype(int)
    df['libelle'] = df['libelle'].astype(str)
    
    # Ajouter une colonne date_traitement avec la date et l'heure actuelles
    df['date_traitement'] = datetime.datetime.now()
    
    return df

df = clean_data(df)

for index, row in df.iterrows():
    try: 
        cur.execute("" \
        "INSERT INTO categories (" \
        "categorie_id, libelle, updated_at) VALUES (%s, %s, %s)",
        (row['categorie_id'], row['libelle'], row['updated_at']))
        conn.commit()
    except psycopg2.IntegrityError as e:
        print(f"Erreur d'intégrité pour la catégorie {row['categorie_id']}: {e}")
        conn.rollback()
