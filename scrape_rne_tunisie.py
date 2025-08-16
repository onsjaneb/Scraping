import requests
import time
import csv
import re
import os

def is_valid_name(name):
    """Vérifie si le nom contient des lettres et n'est pas juste un point ou vide."""
    name = name.strip()
    if not name or name == '.':
        return False
    # Vérifie s'il y a des lettres latines ou arabes
    return bool(re.search(r'[a-zA-Z\u0600-\u06FF]', name))

def extract_company_name(company):
    """Récupère le nom de l'entreprise ou association."""
    categorie = company.get("categorie", "").strip()
    if categorie.lower() == "association":
        nom_association_fr = company.get("nomAssociationFr", "") or ""
        nom_association_ar = company.get("nomAssociationAr", "") or ""
        if is_valid_name(nom_association_fr):
            return nom_association_fr.strip()
        elif is_valid_name(nom_association_ar):
            return nom_association_ar.strip()

    # Sinon, entreprise classique
    denomination = company.get("denominationLatin", "") or ""
    denomination_ar = company.get("denominationAr", "") or ""
    nom_commercial = company.get("nomCommercialFr", "") or ""
    nom_commercial_ar = company.get("nomCommercialAr", "") or ""

    if is_valid_name(nom_commercial):
        return nom_commercial.strip()
    elif is_valid_name(nom_commercial_ar):
        return nom_commercial_ar.strip()
    elif is_valid_name(denomination):
        return denomination.strip()
    elif is_valid_name(denomination_ar):
        return denomination_ar.strip()
    else:
        return ""

# === CONFIG ===
base_url = "https://www.registre-entreprises.tn/rne-api/public/registres/pm"
params = {
    "limit": 50,  # on prend plus d'enregistrements par page
    "notInStatusList": "EN_COURS_CREATION"
}
headers = {
    "User-Agent": "Mozilla/5.0"
}
MAX_RETRIES = 5
RETRY_DELAY = 10

all_companies = []
after_id = None

while True:
    if after_id:
        params["afterId"] = after_id
    else:
        params.pop("afterId", None)

    for retry in range(MAX_RETRIES):
        try:
            response = requests.get(base_url, params=params, headers=headers, timeout=30)
            response.raise_for_status()

            if not response.text.strip():
                print("Réponse vide.")
                raise ValueError("Réponse vide")
                break

            data = response.json()
            break

        except requests.exceptions.ReadTimeout:
            print(f"Timeout. Tentative {retry+1}/{MAX_RETRIES} dans {RETRY_DELAY}s...")
            time.sleep(RETRY_DELAY)
        except (requests.exceptions.RequestException, ValueError) as e:
            print(f"Erreur : {e}")
            break
    else:
        print("Trop d'erreurs. Fin.")
        break

    results = data.get("registres", [])
    if not results:
        print("Fin des données.")
        break

    valid_results = [c for c in results if c]
    all_companies.extend(valid_results)

    print(f"Récupérés : {len(valid_results)} — Total : {len(all_companies)}")

    # STOP si moins que "limit"
    if len(valid_results) < params["limit"]:
        print("Dernière page atteinte.")
        break

    after_id = valid_results[-1]["numRegistre"]
    time.sleep(0.5)

# === Sauvegarde CSV (append si déjà existant)
filename = "entreprises_tunisie.csv"
file_exists = os.path.isfile(filename)

with open(filename, mode="a" if file_exists else "w", newline="", encoding="utf-8") as csvfile:
    writer = csv.writer(csvfile, delimiter=';')
    if not file_exists:
        writer.writerow(["NomEntreprise", "Categorie", "NumRegistre", "IdentifiantUnique"])
    for company in all_companies:
        name = extract_company_name(company)
        writer.writerow([
            name,
            company.get("categorie", ""),
            company.get("numRegistre", ""),
            company.get("identifiantUnique", "")
        ])

print(f"\n Export CSV terminé : {filename} avec {len(all_companies)} nouvelles entreprises.")
