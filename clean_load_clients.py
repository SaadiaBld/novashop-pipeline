# script de chargement des données dans la bdd postgres OLTP

import pandas as pd
import psycopg2
from db import conn, cur
import os
import sys

lot = sys.argv[1] if len(sys.argv) > 1 else "lot1"

os.makedirs(f'data/rejects/{lot}', exist_ok=True)
clients = pd.read_csv(f'data/{lot}/clients.csv', dtype=str)

EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

def clean_clients(df):
    """Nettoyer les données clients brutes et rejeter les lignes non conformes"""
    data = df.copy()
    rejected_parts = []

    data["date_traitement"] = pd.Timestamp.now()
    data["date_naissance"] = pd.to_datetime(data["date_naissance"], errors="coerce")
    data["updated_at"] = pd.to_datetime(data["updated_at"], errors="coerce")

    # Noms : espaces superflus, nom en MAJUSCULES, prénom en Initiale Majuscule
    for col in ["nom", "prenom"]:
        data[col] = (data[col].str.strip()
                     .str.replace(r"\s+", " ", regex=True))
    data["nom"] = data["nom"].str.upper()
    data["prenom"] = data["prenom"].str.title()

    # Téléphone : chaîne vide -> NULL (la ligne est conservée)
    data["telephone"] = data["telephone"].astype("string").str.strip().replace("", pd.NA)

    # E-mail : minuscules puis rejet si format invalide
    data["email"] = data["email"].astype("string").str.strip().str.lower()
    invalid_email = ~data["email"].str.match(EMAIL_REGEX, na=False)
    rej = data.loc[invalid_email].copy()
    rej["motif_rejet"] = "email invalide"
    rejected_parts.append(rej)
    data = data.loc[~invalid_email].copy()

    # Code postal : 5 chiffres exactement
    data["code_postal"] = data["code_postal"].astype("string").str.strip()
    invalid_cp = ~data["code_postal"].str.fullmatch(r"\d{5}", na=False)
    rej = data.loc[invalid_cp].copy()
    rej["motif_rejet"] = "code_postal invalide"
    rejected_parts.append(rej)
    data = data.loc[~invalid_cp].copy()

    # Doublons sur client_id : garder le updated_at le plus récent
    data = data.sort_values("updated_at", ascending=False, na_position="last")
    dup = data.duplicated(subset="client_id", keep="first")
    rej = data.loc[dup].copy()
    rej["motif_rejet"] = "client_id duplique"
    rejected_parts.append(rej)
    data = data.loc[~dup].copy()

    rejected = pd.concat(rejected_parts)
    return data, rejected

#charger les clients nettoyés dans bdd
cleaned_clients, rejected_clients = clean_clients(clients)
rejected_clients.to_csv(f"data/rejects/{lot}/clients.csv", index=False)
erreurs_db = [] #liste pour stocker les lignes rejetées pour cause d'erreur de bdd
to_load = cleaned_clients.astype(object).where(cleaned_clients.notna(), None)
chargees, rejetees_db = 0, 0

for index, row in to_load.iterrows():
    try: 
        cur.execute("""
        INSERT INTO clients (client_id, nom, prenom, email, telephone, adresse, ville, code_postal, date_naissance, updated_at, date_traitement) 
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (client_id) DO UPDATE SET 
                nom = EXCLUDED.nom,
                prenom = EXCLUDED.prenom,
                email = EXCLUDED.email,
                telephone = EXCLUDED.telephone,
                adresse = EXCLUDED.adresse,
                ville = EXCLUDED.ville,
                code_postal = EXCLUDED.code_postal,
                date_naissance = EXCLUDED.date_naissance,
                updated_at = EXCLUDED.updated_at,
                date_traitement = EXCLUDED.date_traitement
        """, (int(row['client_id']), row['nom'], row['prenom'], row['email'], row['telephone'], row['adresse'], row['ville'], row['code_postal'], row['date_naissance'], row['updated_at'], row['date_traitement']))
        conn.commit()
        chargees += 1

    except (psycopg2.Error, ValueError) as e: #on capture toute erreur de bdd
        print(f"Erreur de base de données pour le client {row['client_id']}: {e}")
        conn.rollback()
        erreurs_db.append({
            "client_id": row["client_id"],
            "nom": row["nom"],
            "prenom": row["prenom"],
            "email": row["email"],
            "telephone": row["telephone"],
            "adresse": row["adresse"],
            "ville": row["ville"],
            "code_postal": row["code_postal"],
            "date_naissance": row["date_naissance"],
            "updated_at": row["updated_at"],
            "date_traitement": row["date_traitement"],
            "motif_rejet": f"erreur base de données: {str(e).strip()}"
        })
        rejetees_db += 1

rejetees = len(rejected_clients) + rejetees_db

cur.execute("""
    INSERT INTO journal_chargement (fichier, lot, lignes_lues, lignes_chargees, lignes_rejetees)
    VALUES (%s, %s, %s, %s, %s)
""", ("clients.csv", lot, len(clients), chargees, rejetees))
conn.commit()

if erreurs_db:
    pd.DataFrame(erreurs_db).reindex(columns=rejected_clients.columns).to_csv(
        f"data/rejects/{lot}/clients.csv", mode="a", header=False, index=False
    )
print(f"clients: {len(clients)} lus, {chargees} chargés, {rejetees} rejetés")

cur.close()
conn.close()