BEGIN;
CREATE TABLE IF NOT EXISTS categories (
    categorie_id INT PRIMARY KEY,
    libelle text ,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    date_traitement TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS clients(
    client_id INT PRIMARY KEY,
    nom text ,
    prenom text ,
    email text,
    telephone text,
    adresse text ,
    ville text ,
    code_postal text,
    date_naissance DATE,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    date_traitement TIMESTAMP DEFAULT CURRENT_TIMESTAMP

);

CREATE TABLE IF NOT EXISTS produits(
    produit_id INT PRIMARY KEY,
    libelle text ,
    categorie_id INT REFERENCES categories(categorie_id),
    prix NUMERIC(10, 2),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    date_traitement TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ventes (
    vente_id INT PRIMARY KEY,
    date_vente TIMESTAMP,
    client_id INT REFERENCES clients(client_id),
    produit_id INT REFERENCES produits(produit_id),
    quantite INT,
    montant NUMERIC(10, 2),
    date_traitement TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS journal_chargement (
    id SERIAL PRIMARY KEY,
    fichier TEXT,
    lot TEXT,
    date_traitement TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    lignes_lues INT,
    lignes_chargees INT,
    lignes_rejetees INT
);
END;