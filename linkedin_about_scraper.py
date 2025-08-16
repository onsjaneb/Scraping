import time
from bs4 import BeautifulSoup
import re
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from bs4 import BeautifulSoup
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.action_chains import ActionChains

# === CONFIGURATION ===
CHROMEDRIVER_PATH = "C:/Users/onesj/chromedriver/chromedriver.exe"
USER_DATA_DIR = "C:/Users/onesj/selenium-profile"
INPUT_FILE = "C:/Users/onesj/OneDrive/Desktop/pfe/linkedin_companies_links.csv"
OUTPUT_FILE = "entreprises_infos.csv"
WAIT_TIME = 10
RESTART_BROWSER_EVERY = 30  # Redémarrer le navigateur tous les 30 liens

# === Charger les liens ===
df_links = pd.read_csv(INPUT_FILE)
about_links = df_links['link'].dropna().unique()

results = []

def extract_addresses(driver):
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    adresse_finale = ""
    nb_lieux = 0

    # === Étape 1 : Détection du nombre de lieux
    lieux_div = soup.find("div", class_="org-locations-module__card-spacing")
    if lieux_div:
        h3_lieux = lieux_div.find("h3")
        if h3_lieux:
            lieux_text = h3_lieux.get_text(strip=True)
            print(f"[INFO] Texte détecté : {lieux_text}")
            if "Lieux" in lieux_text:
                try:
                    nb_lieux = int(lieux_text.split("(")[1].split(")")[0])
                    print(f"[INFO] Nombre de lieux détectés : {nb_lieux}")
                except:
                    print("[ERREUR] Impossible d'extraire le nombre de lieux.")
    else:
        print("[INFO] Aucune section de lieux détectée (carte absente).")

    # === Étape 2 : Cas Lieux (1)
    if nb_lieux == 1:
        try:
            text = lieux_div.get_text(separator=" ").strip() if lieux_div else ""
            address_match = re.search(r"(?:Siège Social|Adresse principale)\s*(.*?)\s*Obtenir l’itinéraire", text)
            if address_match:
                adresse = address_match.group(1).strip()
                print(f"[ADRESSE FINALE] ➤ {adresse}")
                return adresse
            else:
                # Fallback : chercher une ligne avec "TN" dans tout le texte du bloc
                possible_lines = [line.strip() for line in text.split("\n") if "TN" in line or "Tunisie" in line]
                if possible_lines:
                    print(f"[ADRESSE FINALE] ➤ {possible_lines[0]}")
                    return possible_lines[0]
                print("[ADRESSE FINALE] ➤ Adresse non extraite depuis bloc texte.")
        except Exception as e:
            print(f"[ERREUR] Extraction adresse Lieux (1) : {e}")

    # === Étape 3 : Cas Lieux (>1) – clics sur la carte
    if nb_lieux > 1:
        try:
            circles = driver.find_elements(By.CSS_SELECTOR, "g.highcharts-markers path.highcharts-point")
            print(f"[INFO] {len(circles)} cercle(s) détecté(s) sur la carte.")

            lieux_tunisie = [
                "Tunisie", "TN", "Tunis", "Sousse", "Sfax", "Ariana", "Monastir",
                "Ben Arous", "Nabeul", "Bizerte", "Kairouan", "Gabès", "Gafsa", "Mahdia"
            ]
            adresses_tunisie = []
            actions = ActionChains(driver)

            # Compter le nombre initial de cercles
            total_cercles = len(driver.find_elements(By.CSS_SELECTOR, "g.highcharts-markers path.highcharts-point"))
            
            if total_cercles == 0:
                print("[INFO] Aucun cercle sur la carte. Tentative d'extraction depuis les sections d'adresses listées...")
                try:
                    #on cherche tous les blocs d'adresses présents directement
                    cards = driver.find_elements(By.CSS_SELECTOR, "div.org-location-card")
                    for card in cards:
                        paragraphs = card.find_elements(By.TAG_NAME, "p")
                        full_text = " ".join(p.text.strip() for p in paragraphs if p.text.strip())
                        if any(ville.lower() in full_text.lower() for ville in lieux_tunisie):
                            adresses_tunisie.append(full_text)
                            print(f"[INFO] ✅ Adresse trouvée en Tunisie (liste sans carte) : {full_text}")
                        else:
                            print(f"[INFO] ❌ Adresse ignorée (hors Tunisie ou vide) : {full_text}")
                except Exception as e :
                    print(f"[ERREUR] Échec de l'extraction depuis les cartes d'adresses : {e}")

            else:
                print(f"[INFO] {total_cercles} cercle(s) détecté(s) sur la carte. Début du traitement...")
                for i in range(total_cercles):
                    try:
                        # Rechercher les cercles à chaque itération pour éviter stale reference
                        cercles = driver.find_elements(By.CSS_SELECTOR, "g.highcharts-markers path.highcharts-point")
                        if i >= len(cercles):
                            print (f"[WARN] Moins de cercles détectés après actualisation du DOM.")
                            break
                        cercle = cercles[i]
                        print(f"[INFO] Clic sur le cercle #{i+1}")
                        actions.move_to_element(cercle).click().perform()
                        time.sleep(2)

                        adresse_trouvee = False

                        # Vérifie s'il y a plusieurs adresses ou une seule
                        cards = driver.find_elements(By.CSS_SELECTOR, "div.org-location-card")
                        if cards:
                            print(f"[INFO] 📍 Une ou plusieurs adresses détectées ({len(cards)})")
                            for card in cards:
                                paragraphs = card.find_elements(By.TAG_NAME, "p")
                                full_text = " ".join(p.text.strip() for p in paragraphs if p.text.strip())
                                if any(ville.lower() in full_text.lower() for ville in lieux_tunisie):
                                    adresses_tunisie.append(full_text)
                                    adresse_trouvee = True
                                    print(f"[INFO] ✅ Adresse trouvée en Tunisie : {full_text}")
                                else:
                                    print(f"[INFO] ❌ Adresse ignorée (hors Tunisie) : {full_text}")
                        else:
                            # Une seule adresse présente
                            adresses_p = driver.find_elements(By.CSS_SELECTOR, "div.org-location-card p")
                            for p in adresses_p:
                                texte = p.text.strip()
                                if any(ville.lower() in texte.lower() for ville in lieux_tunisie):
                                    print(f"[INFO] ✅ Adresse trouvée en Tunisie : {texte}")
                                    adresses_tunisie.append(texte)
                                    adresse_trouvee = True
                                    print(f"[INFO] ✅ Adresse trouvée en Tunisie : {texte}")
                                else:
                                    print(f"[INFO] ❌ Adresse ignorée (hors Tunisie) : {texte}")

                        if not adresse_trouvee:  
                            try:
                                close_btn = WebDriverWait(driver, 3).until(
                                    EC.element_to_be_clickable((
                                        By.XPATH,
                                        "//button[contains(@aria-label, 'Fermer') or contains(@class, 'artdeco-modal__dismiss')]"
                                    ))
                                )
                                close_btn.click()
                                print("[INFO] ❌ Adresse non tunisienne — Popup fermé.")
                                time.sleep(1)
                            except:
                                print("[WARN] ❌ Impossible de fermer le popup (bouton non trouvé).")

                    except Exception as e:
                        print(f"[WARN] Échec clic cercle #{i+1} : {e}")
                    
            if adresses_tunisie:
                print(f"[ADRESSES TUNISIE] ➤ {adresses_tunisie}")
                for idx, adr in enumerate(adresses_tunisie):
                    print(f"  {idx}. {adr}")
                    return " | ".join(adresses_tunisie)
            else:
                print("[INFO] Aucun cercle n'a révélé une adresse en Tunisie.")
        except Exception as e:
            print(f"[ERREUR] Analyse carte SVG : {e}")

    # === Étape 4 : Fallback - chercher "Siège social"
    print("[INFO] Carte absente ou aucun lieu trouvé. Recherche du siège social...")
    siège_social_tag = soup.find("dt", string=lambda t: t and "Siège social" in t)
    if siège_social_tag:
        dd_tag = siège_social_tag.find_next("dd")
        if dd_tag:
            adresse_finale = dd_tag.get_text(strip=True)
            print(f"[ADRESSE] Adresse du siège social : {adresse_finale}")
            return adresse_finale

    # === Étape 5 : Dernier Fallback - texte brut contenant TN ou Tunisie
    full_text = soup.get_text(separator=" ")
    for line in full_text.split("\n"):
        if "TN" in line or "Tunisie" in line:
            cleaned = line.strip()
            if 5 < len(cleaned) < 200:
                print(f"[INFO] Fallback texte brut : {cleaned}")
                return cleaned

    print("[ADRESSE FINALE] ➤ Adresse introuvable")
    return ""


def create_driver():
    options = Options()
    options.add_argument(f"user-data-dir={USER_DATA_DIR}")
    options.add_argument("profile-directory=Default")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-gpu")
    return webdriver.Chrome(service=Service(CHROMEDRIVER_PATH), options=options)

driver = create_driver()
wait = WebDriverWait(driver, WAIT_TIME)

# === Scraping Loop ===
for index, link in enumerate(about_links, start=1):
    print(f"[{index}/{len(about_links)}] 🔍 Traitement : {link}")

    try:
        driver.get(link)
        time.sleep(3)
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))

        soup = BeautifulSoup(driver.page_source, "html.parser")

        def extract_text(css_selector):
            el = soup.select_one(css_selector)
            return el.get_text(strip=True) if el else ""

        nom = extract_text("h1")
        desc_tag = soup.find('p', class_='break-words white-space-pre-wrap t-black--light text-body-medium')
        description = desc_tag.get_text(strip=True) if desc_tag else "Non trouvée"

        
        secteur = extract_text("dt:has(h3:-soup-contains('Secteur')) + dd")
        specialisations = extract_text("dt:has(h3:-soup-contains('Spécialisations')) + dd")
        logo_el = soup.select_one("img.org-top-card-primary-content__logo")
        if not logo_el:
            logo_el = soup.select_one("img.org-top-card-module__logo")
        logo = logo_el["src"] if logo_el else ""
        site_el = soup.select_one("dt:has(h3:-soup-contains('Site web')) + dd a")
        site_web = site_el["href"] if site_el else ""
        

        results.append({
            "Nom": nom,
            "Lien": link.replace("/about", ""),
            "Adresse": extract_addresses(driver),
            "Secteur": secteur,
            "Spécialisations": specialisations,
            "Description": description,
            "Logo": logo,
            "Site Web": site_web
        })

    except TimeoutException:
        print(f"⏰ Timeout : {link}")
    except WebDriverException as e:
        print(f"❌ Erreur Selenium : {str(e)}")
    except Exception as e:
        print(f"⚠️ Erreur inattendue : {str(e)}")

    # 🔁 Redémarrer le navigateur tous les N liens
    if index % RESTART_BROWSER_EVERY == 0:
        print("♻️ Redémarrage du navigateur pour éviter les plantages...")
        try:
            driver.quit()
        except Exception:
            pass
        time.sleep(5)
        driver = create_driver()
        wait = WebDriverWait(driver, WAIT_TIME)

    # 💾 Sauvegarde intermédiaire tous les 20 liens
    if index % 20 == 0:
        pd.DataFrame(results).to_csv(OUTPUT_FILE, index=False, sep=';', encoding='utf-8-sig')
        print(f"💾 Sauvegarde intermédiaire à {index} entreprises")

    time.sleep(5)

# === Sauvegarde finale ===
driver.quit()
pd.DataFrame(results).to_csv(OUTPUT_FILE, index=False, sep=';', encoding='utf-8-sig')
print(f"\n✅ Extraction terminée. Résultats dans : {OUTPUT_FILE}")
