# script de copie des tables de la bdd postgres OLTP vers la bdd postgres OLAP (staging)

import os
import dotenv
import psycopg2

dotenv.load_dotenv()

#liste des tables avec champs et type de l'oltp
tables_oltp = {
    "categories": {
        "categorie_id": "integer",
        "libelle": "text",
        "updated_at": "timestamp",
        "date_traitement": "timestamp",
    },
    "clients": {
        "client_id": "integer",
        "nom": "text",
        "prenom": "text",
        "email": "text",
        "telephone": "text",
        "adresse": "text",
        "ville": "text",
        "code_postal": "text",
        "date_naissance": "date",
        "updated_at": "timestamp",
        "date_traitement": "timestamp",
    },
    "produits": {
        "produit_id": "integer",
        "libelle": "text",
        "categorie_id": "integer",
        "prix": "numeric(10,2)",
        "updated_at": "timestamp",
        "date_traitement": "timestamp",
    },
    "ventes": {
        "vente_id": "integer",
        "date_vente": "timestamp",
        "client_id": "integer",
        "produit_id": "integer",
        "quantite": "integer",
        "montant": "numeric(10,2)",
        "date_traitement": "timestamp",
    },
}

def connect_oltp():
    conn_oltp = psycopg2.connect(
        host=os.environ.get("DB_HOST"),
        dbname=os.environ.get("DB_NAME"),
        user=os.environ.get("DB_USER"),
        password=os.environ.get("DB_PASSWORD"),
        port=5432
    )
    return conn_oltp

def connect_olap():
    conn_olap = psycopg2.connect(
        host=os.environ.get("DB_OLAP_HOST"),
        dbname=os.environ.get("DB_OLAP_NAME"),
        user=os.environ.get("DB_OLAP_USER"),
        password=os.environ.get("DB_OLAP_PASSWORD"),
        port=5433
    )
    return conn_olap

def create_staging_tables(cur_olap, table_name, columns):
    cols = ", ".join(f"{name} {typ}" for name, typ in columns.items())
    DDL = f"CREATE TABLE IF NOT EXISTS staging.{table_name} ({cols});"
    cur_olap.execute(DDL)

def clear_staging_tables(cur_olap, table_name):
    #vider les tables si relance
    cur_olap.execute(f"TRUNCATE staging.{table_name}")

def read_oltp_table(cur_oltp, table_name, columns):
    col_names = ", ".join(columns)
    cur_oltp.execute(f"SELECT {col_names} FROM {table_name}")
    rows = cur_oltp.fetchall()
    return rows

def insert_rows_into_staging(cur_olap, table_name, columns, rows):
    if not rows:
        return
    col_names = ", ".join(columns)
    placeholders = ", ".join(["%s"] * len(columns))
    query = f"INSERT INTO staging.{table_name} ({col_names}) VALUES ({placeholders})"
    cur_olap.executemany(query, rows)

def main():
    conn_oltp = connect_oltp()
    conn_olap = connect_olap()
    try:
        with conn_oltp.cursor() as cur_oltp, conn_olap.cursor() as cur_olap:
            cur_oltp.execute("SET ROLE engineer")
            cur_olap.execute("SET ROLE engineer")

            for table_name, columns in tables_oltp.items():
                create_staging_tables(cur_olap, table_name, columns)
                clear_staging_tables(cur_olap, table_name)
                rows = read_oltp_table(cur_oltp, table_name, columns)
                insert_rows_into_staging(cur_olap, table_name, columns, rows)
                print(f"Table {table_name} copied to staging with {len(rows)} rows.")

        conn_olap.commit()
    except Exception as e:
        conn_olap.rollback()
        raise
    finally:
        conn_oltp.close()
        conn_olap.close()

if __name__ == "__main__":
    main()

