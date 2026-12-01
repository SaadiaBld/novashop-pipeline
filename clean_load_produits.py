import pandas as pd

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
    rej["motif_rejet"] = "prix manquant ou illisible"
    rejected_parts.append(rej)
    data = data.loc[~mask_invalide].copy()

    mask_negatif = data["prix"] <= 0
    rej = data.loc[mask_negatif].copy()
    rej["motif_rejet"] = "prix negatif ou nul"
    rejected_parts.append(rej)
    data = data.loc[~mask_negatif].copy()

    #rejeter clé categorie inexistante
    liste_categories = pd.read_sql("SELECT distinct categorie_id FROM categories", conn)

    invalid_categorie = ~data["categorie_id"].isin(liste_categories["categorie_id"])
    rej = data.loc[invalid_categorie].copy()
    rej["motif_rejet"] = "categorie_id invalide"
    rejected_parts.append(rej)

    #filtrer les lignes avec categorie_id invalide
    data = data.loc[~invalid_categorie].copy()


    rejected = pd.concat(rejected_parts)
    return data, rejected