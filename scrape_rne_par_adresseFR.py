import requests
import time
import csv
import os
import re

def is_valid_name(name):
    """Vérifie si le nom contient des lettres et n'est pas juste un point ou vide."""
    name = name.strip()
    if not name or name == '.':
        return False
    # Vérifie s'il y a des lettres latines ou arabes
    return bool(re.search(r'[a-zA-Z\u0600-\u06FF]', name))

def extract_company_name(company):
    categorie = company.get("categorie", "").strip().lower()

    if categorie == "association":
        nom_asso_fr = company.get("nomAssociationFr", "").strip()
        nom_asso_ar = company.get("nomAssociationAr", "").strip()

        if is_valid_name(nom_asso_fr):
            return nom_asso_fr
        elif is_valid_name(nom_asso_ar):
            return nom_asso_ar
        else:
            return ""

    # Sinon, entreprise normale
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
    "limit": 10,
    "rueSiegeFr": "Sousse",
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
            response = requests.get(base_url, params=params, headers=headers, timeout=20)
            response.raise_for_status()

            if not response.text.strip():
                print("❌ Réponse vide.")
                raise ValueError("Réponse vide")
                break

            data = response.json()
            break

        except requests.exceptions.ReadTimeout:
            print(f"⏳ Timeout. Tentative {retry+1}/{MAX_RETRIES} dans {RETRY_DELAY}s...")
            time.sleep(RETRY_DELAY)
        except (requests.exceptions.RequestException, ValueError) as e:
            print(f"❌ Erreur : {e}")
            break
    else:
        print("⚠️ Trop d'erreurs. Fin.")
        break

    results = data.get("registres", [])
    if not results:
        print("Fin des données.")
        break

    valid_results = [c for c in results if c]  # éliminer les None
    all_companies.extend(valid_results)

    print(f"Récupérés : {len(valid_results)} — Total : {len(all_companies)}")

    # 🚫 STOP si le nombre de résultats est inférieur à la limite
    if len(valid_results) < params["limit"]:
        print("✅ Dernière page atteinte.")
        break

    after_id = valid_results[-1]["numRegistre"]

    time.sleep(0.5)

# === Sauvegarde CSV
filename = "entreprises_sousse.csv"

# Vérifie si le fichier existe
file_exists = os.path.isfile(filename)

# Ouvre le fichier en mode ajout si déjà existant, sinon en écriture
with open(filename, mode="a" if file_exists else "w", newline="", encoding="utf-8") as csvfile:
    writer = csv.writer(csvfile, delimiter=';')
    
    # Écrit l'en-tête uniquement si le fichier est nouveau
    if not file_exists:
        writer.writerow(["NomEntreprise", "Categorie"])
    
    # Ajoute les lignes
    for company in all_companies:
        name = extract_company_name(company)
        writer.writerow([name, company.get("categorie", "")])

print(f"\n✅ Export CSV terminé : {filename} avec {len(all_companies)} entreprises ajoutées.")
