# script de copie des tables de la bdd postgres OLTP vers la bdd postgres OLAP (staging)

import os
import pandas as pd
import psycopg2
from db import conn, cur
conn_oltp = psycopg2.connect(
    host=os.environ.get("DB_HOST"),
    dbname=os.environ.get("DB_NAME"),
    user=os.environ.get("DB_USER"),
    password=os.environ.get("DB_PASSWORD"),
    port=5432
)
cur_oltp = conn_oltp.cursor()

#lire les donnees de oltp
cur_oltp.execute("SELECT * FROM produits;")
produits = cur_oltp.fetchall()

cur_oltp.execute("SELECT * FROM categories;")
categories = cur_oltp.fetchall()

cur_oltp.execute("SELECT * FROM clients;")
clients = cur_oltp.fetchall()

#creer les tables staging dans la bdd OLAP si elles n'existent pas
query_create_tables = """
CREATE TABLE IF NOT EXISTS staging.produits (copy of produits table structure);
CREATE TABLE IF NOT EXISTS staging.categories (copy of categories table structure);
CREATE TABLE IF NOT EXISTS staging.clients (copy of clients table structure);
"""

conn_olap = psycopg2.connect(
    host=os.environ.get("DB_OLAP_HOST"),
    dbname=os.environ.get("DB_OLAP_NAME"),
    user=os.environ.get("DB_OLAP_USER"),
    password=os.environ.get("DB_OLAP_PASSWORD"),
    port=5433
)
cur_olap = conn_olap.cursor()
cur_olap.execute(query_create_tables)


#inserer les donnnees dans les tables staging de la bdd OLAP


query = """insert into staging.produits; "/
"insert into staging.categories select * from categories; "/
"insert into staging.clients select * from clients; "/
"""
cur_olap.execute(query)