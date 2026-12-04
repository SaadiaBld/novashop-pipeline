#config connexion postgres
import dotenv
import os
import psycopg2

# Charger les variables d'environnement depuis le fichier .env
dotenv.load_dotenv()
host = os.getenv("DB_HOST")
dbname = os.getenv("DB_NAME")
user = os.getenv("DB_USER")
password = os.getenv("DB_PASSWORD")

conn = psycopg2.connect(f"host={host} dbname={dbname} user={user} password={password}")  #chaine de connexion à la bdd, ici on ouvre une connexion à la base de données PostgreSQL en utilisant les informations d'identification stockées dans les variables d'environnement.
cur = conn.cursor() #curseur = objet qui permet d'envoyer des requetes sql et de recuperer des resultats. Il est créé à partir de la connexion à la base de données.

cur.execute("SET ROLE engineer")

#charger les fichiers sql pour créer les tables
with open('sql/oltp/init_table.sql', 'r') as f:
    sql = f.read()
    cur.execute(sql)
    conn.commit()
