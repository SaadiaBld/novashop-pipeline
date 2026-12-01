import pandas as pd
import psycopg2
from db import conn, cur

def clean_produits(df):
    """Nettoyer les données produits brutes et rejeter les lignes non conformes"""
    data = df.copy()
    rejected_parts = []

    data["date_traitement"] = pd.Timestamp.now()
    data["updated_at"] = pd.to_datetime(data["updated_at"], errors="coerce")

    # prix : décimal à 2 chiffres, strictement positif
    prix = pd.to_numeric(
        data["prix"].astype("string").str.strip().str.replace(",", ".", regex=False),
        errors="coerce"
    )
    data["prix"] = prix.round(2)

    mask_invalide = data["prix"].isna()
    rej = data.loc[mask_invalide].copy()
    rej["motif_rejet"] = "prix manquant, illisible, negatif ou nul"
    rejected_parts.append(rej)
    data = data.loc[~mask_invalide].copy()

    mask_negatif = data["prix"] <= 0
    rej = data.loc[mask_negatif].copy()
    rej["motif_rejet"] = "prix negatif ou nul"
    rejected_parts.append(rej)
    data = data.loc[~mask_negatif].copy()

    #rejeter clé categorie inexistante
    cur.execute("SELECT distinct categorie_id FROM categories")
    categories_valides = {r[0] for r in cur.fetchall()}    # ensemble d'entiers : {1, 2, 3}

    data["categorie_id"] = pd.to_numeric(data["categorie_id"], errors="coerce")
    invalid_categorie = ~data["categorie_id"].isin(categories_valides)
    rej = data.loc[invalid_categorie].copy()
    rej["motif_rejet"] = "categorie_id invalide"
    rejected_parts.append(rej)
    data = data.loc[~invalid_categorie].copy()

    #dedoublonner sur produit_id : garder le updated_at le plus récent
    data = data.sort_values("updated_at", ascending=False, na_position="last")
    dup = data.duplicated(subset="produit_id", keep="first")
    rej = data.loc[dup].copy()
    rej["motif_rejet"] = "produit_id duplique"
    rejected_parts.append(rej)
    data = data.loc[~dup].copy()

    rejected = pd.concat(rejected_parts)
    return data, rejected

produits = pd.read_csv('data/lot1/produits.csv', dtype=str)
cleaned_prod, rejected_prod = clean_produits(produits)
rejected_prod.to_csv("data/rejects/produits.csv", index=False)
erreurs_db = [] #liste pour stocker les lignes rejetées pour cause d'erreur de bdd
to_load = cleaned_prod.astype(object).where(cleaned_prod.notna(), None)

for index, row in to_load.iterrows():
    try:
        cur.execute("""
            INSERT INTO produits (produit_id, libelle, categorie_id, prix, updated_at, date_traitement)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (produit_id) DO UPDATE SET
                libelle = EXCLUDED.libelle,
                categorie_id = EXCLUDED.categorie_id,
                prix = EXCLUDED.prix,
                updated_at = EXCLUDED.updated_at,
                date_traitement = EXCLUDED.date_traitement
        """, (int(row["produit_id"]), row["libelle"], int(row["categorie_id"]),
              row["prix"], row["updated_at"], row["date_traitement"]))
        conn.commit()
    except (psycopg2.Error, ValueError) as e:
        print(f"Erreur de base de données pour le produit {row['produit_id']}: {e}")
        conn.rollback()
        erreurs_db.append({
            "produit_id": row["produit_id"],
            "libelle": row["libelle"],
            "categorie_id": row["categorie_id"],
            "prix": row["prix"],
            "updated_at": row["updated_at"],
            "date_traitement": row["date_traitement"],
            "motif_rejet": f"erreur base de données: {str(e).strip()}",
        })

cur.close()
conn.close()