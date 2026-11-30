# script de chargement des données dans la bdd postgres OLTP
# integre les verifications de contraintes d'intégrité référentielle et d'unicité
import psycopg2
import pandas as pd
import datetime
import dotenv
import os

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
if not os.path.exists('data/rejects'):
    os.makedirs('data/rejects')
    #verifier l'existance du fichier de rejet et le créer s'il n'existe pas
if not os.path.exists('data/rejects/categories.csv'):
    f = open('data/rejects/categories.csv', 'x')
    #champs du csv de rejet
    with open('data/rejects/categories.csv', 'w') as f:
        f.write('categorie_id,libelle,updated_at,error_message\n')

#charger les csv du lot 
df = pd.read_csv('data/lot1/categories.csv')

def clean_data(df):
    # Supprimer les doublons
    duplicates = df.duplicated(subset=['categorie_id'])
    if duplicates.any():
        print(f"Doublons trouvés pour les catégories : {df[duplicates]}")
        with open('data/rejected_lines.csv', 'w') as f:
                f.write(duplicates.to_csv(index=False, header=False))

    # Supprimer les doublons
    df = df.drop_duplicates(subset=['categorie_id'])
    
    # Supprimer les lignes avec des valeurs manquantes dans les colonnes critiques
    null_columns = df[['categorie_id', 'libelle']].isnull().any(axis=1)
    if null_columns.any():
        print(f"Lignes avec des valeurs manquantes : {df[null_columns]}")
        with open('data/rejected_lines.csv', 'a') as f:
                f.write(df[null_columns].to_csv(index=False, header=False))

    #suppeimr les lignes avec des valeurs manquantes dans les colonnes critiques
    df = df.dropna(subset=['categorie_id', 'libelle'])

    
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
        cur.execute ("ALTER TABLE categories ADD COLUMN date_traitement TIMESTAMP DEFAULT CURRENT_TIMESTAMP;")
        conn.commit()
    except psycopg2.IntegrityError as e:
        print(f"Erreur d'intégrité pour la catégorie {row['categorie_id']}: {e}")
        conn.rollback()
