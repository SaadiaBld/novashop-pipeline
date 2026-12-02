import pandas as pd
import os
import psycopg2
from db import conn, cur

def clean_ventes(df):
    data = df.copy()
    rejected_parts = []

    def rejeter(mask, motif):
        nonlocal data
        rej = data.loc[mask].copy()
        rej["motif_rejet"] = motif
        rejected_parts.append(rej)
        data = data.loc[~mask].copy()

    data["date_traitement"] = pd.Timestamp.now()

    # Clés externes : ce qui existe en base
    cur.execute("SELECT client_id FROM clients")
    clients_valides = {r[0] for r in cur.fetchall()}
    cur.execute("SELECT produit_id, prix FROM produits")
    prix_produits = {r[0]: float(r[1]) for r in cur.fetchall()}

    for col in ["vente_id", "client_id", "produit_id"]:
        data[col] = pd.to_numeric(data[col], errors="coerce")

    rejeter(data["vente_id"].isna(), "vente_id manquant")
    rejeter(~data["client_id"].isin(clients_valides), "client_id inexistant")
    rejeter(~data["produit_id"].isin(prix_produits.keys()), "produit_id inconnu")

    # Quantité entière > 0
    qte = pd.to_numeric(data["quantite"], errors="coerce")
    data["quantite"] = qte
    rejeter(qte.isna() | (qte % 1 != 0) | (qte <= 0), "quantite invalide")

    # Date valide, pas dans le futur
    data["date_vente"] = pd.to_datetime(data["date_vente"], errors="coerce")
    rejeter(data["date_vente"].isna(), "date invalide")
    rejeter(data["date_vente"] > pd.Timestamp.now(), "date dans le futur")

    # Montant = quantité × prix (tolérance 0,01)
    data["montant"] = pd.to_numeric(
        data["montant"].astype("string").str.strip().str.replace(",", ".", regex=False),
        errors="coerce"
    )
    rejeter(data["montant"].isna(), "montant illisible")
    attendu = data["quantite"] * data["produit_id"].map(prix_produits)
    rejeter((data["montant"] - attendu).abs() > 0.01 + 1e-9, "montant incoherent")

    # Doublons dans le fichier : garder la première occurrence
    rejeter(data.duplicated(subset="vente_id", keep="first"), "vente_id duplique")

    rejected = (pd.concat(rejected_parts) if rejected_parts
                else pd.DataFrame(columns=list(data.columns) + ["motif_rejet"]))
    return data, rejected

ventes = pd.read_csv(f"data/lot2/ventes.csv", dtype=str)
clean, rejected = clean_ventes(ventes)

os.makedirs("data/rejects/lot2", exist_ok=True)

rejected.to_csv("data/rejects/lot2/ventes.csv", index=False)
erreurs_db = []
chargees = 0
to_load = clean.astype(object).where(clean.notna(), None)

for index, row in to_load.iterrows():
    try:
        cur.execute("""
            INSERT INTO ventes (vente_id, date_vente, client_id, produit_id,
                                quantite, montant, date_traitement)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (vente_id) DO NOTHING
        """, (int(row["vente_id"]), row["date_vente"], int(row["client_id"]),
              int(row["produit_id"]), int(row["quantite"]), row["montant"],
              row["date_traitement"]))
        conn.commit()
        if cur.rowcount == 1:
            chargees += 1
        
    except (psycopg2.Error, ValueError) as e:
        conn.rollback()
        print(f"Erreur de base de données pour la vente {row['vente_id']}: {e}")
        erreurs_db.append({**row.to_dict(),
                           "motif_rejet": f"erreur base de données: {str(e).strip()}"})

if erreurs_db:
    pd.DataFrame(erreurs_db).reindex(columns=rejected.columns).to_csv(
        "data/rejects/lot2/ventes.csv", mode="a", header=False, index=False)

cur.execute("""
    INSERT INTO journal_chargement (fichier, lot, lignes_lues, lignes_chargees, lignes_rejetees)
    VALUES (%s, %s, %s, %s, %s)
""", ("ventes.csv", "lot2", len(ventes), chargees, (len(rejected) + len(erreurs_db))))
conn.commit()


print(f"ventes: {len(ventes)} lues, {chargees} chargées ,"
      f"{len(rejected) + len(erreurs_db)} rejetées")

cur.close()
conn.close()