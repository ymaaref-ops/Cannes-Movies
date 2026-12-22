"""
Scraper de la rétrospective du Festival de Cannes (1946 -> 2026).

Pour chaque année : https://www.festival-cannes.com/retrospective/<année>/
  -> on récupère la liste des films
Pour chaque film : https://www.festival-cannes.com/f/<slug>/
  -> titre, réalisateur(s), année de production, pays, synopsis, prix,
     sélections, crédits (équipe technique), casting (acteur + rôle)
Pour chaque réalisateur : https://www.festival-cannes.com/p/<slug>/
  -> origine (pays affiché sous son nom)

Usage :
    python cannes_scraper.py --test              # test rapide : 5 films -> donnees_test/
    python cannes_scraper.py --test 20 --start 1960 --end 1960
    python cannes_scraper.py --start 2024 --end 2026   # quelques années -> donnees_test/
    python cannes_scraper.py                     # scraping complet -> donnees/
    python cannes_scraper.py --workers 4         # moins de requêtes en parallèle

Seul le scraping complet (sans --test, --start ni --end) écrit dans donnees/ :
les données complètes ne peuvent donc pas être écrasées par un test.

Reprenable : chaque page scrapée est écrite tout de suite dans donnees/cache/ (le dossier
donnees/ est à côté de scraping/). Si tu l'arrêtes (Ctrl+C) et le relances, il saute ce qui
est déjà fait.
À la fin il génère donnees/cannes_films.json et donnees/cannes_films.csv.
"""

import argparse
import csv
import json
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE = "https://www.festival-cannes.com"
RETRO_URL = BASE + "/retrospective/"
YEAR_URL = BASE + "/retrospective/{year}/"
# En-têtes copiés depuis une vraie requête du navigateur (curl converter).
# On ne garde PAS le cookie "cf_clearance" : c'est un jeton Cloudflare temporaire,
# lié à ton navigateur, et le site répond très bien sans lui.
HEADERS = {
    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/jxl,image/avif,"
              "image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
    "accept-language": "fr-FR,fr;q=0.9,en;q=0.8",
    "cache-control": "max-age=0",
    "priority": "u=0, i",
    "referer": "https://www.festival-cannes.com/retrospective/",
    "sec-ch-ua": '"Google Chrome";v="159", "Not/A)Brand";v="8", "Chromium";v="159"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"macOS"',
    "sec-fetch-dest": "document",
    "sec-fetch-mode": "navigate",
    "sec-fetch-site": "same-origin",
    "sec-fetch-user": "?1",
    "upgrade-insecure-requests": "1",
    "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36",
}
COOKIES = {"wp-wpml_current_language": "fr"}  # force la version française du site

ROOT = Path(__file__).resolve().parent.parent  # racine du projet : scraping/ et donnees/
DATA_DIR = ROOT / "donnees"        # données complètes (scraping complet uniquement)
TEST_DIR = ROOT / "donnees_test"   # tout autre lancement (mode test, --start/--end)


def chemins(dossier):
    """Renvoie les 4 fichiers utilisés par le script, à l'intérieur d'un dossier donné."""
    cache = dossier / "cache"  # sauvegarde au fil de l'eau (permet la reprise)
    cache.mkdir(parents=True, exist_ok=True)
    return {"films_cache": cache / "cannes_films.jsonl",
            "realisateurs_cache": cache / "cannes_realisateurs.jsonl",
            "json": dossier / "cannes_films.json",
            "csv": dossier / "cannes_films.csv"}

_local = threading.local()


def get_session():
    # une session requests par thread
    if not hasattr(_local, "session"):
        _local.session = requests.Session()
        _local.session.headers.update(HEADERS)
        _local.session.cookies.update(COOKIES)
    return _local.session


def fetch(url, delay, retries=3):
    """Télécharge une page avec quelques nouvelles tentatives en cas d'erreur."""
    for attempt in range(1, retries + 1):
        try:
            time.sleep(delay)
            r = get_session().get(url, timeout=20)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.text
        except requests.RequestException as e:
            if attempt == retries:
                print(f"  !! échec {url} : {e}")
                return None
            time.sleep(2 * attempt)


def clean(text):
    """Supprime les retours à la ligne et les espaces en trop : '  A \\n B ' -> 'A B'."""
    return " ".join((text or "").split())


# ---------------------------------------------------------------- années

def get_years(delay):
    """Liste des années disponibles (il n'y a pas eu de festival en 1948 et 1950)."""
    html = fetch(RETRO_URL, delay)
    years = set()
    if html:
        # les années sont dans le menu déroulant de la page :
        # <option value="https://www.festival-cannes.com/retrospective/1946/">
        for option in BeautifulSoup(html, "html.parser").find_all("option", value=True):
            morceaux = option["value"].rstrip("/").split("/")
            if len(morceaux) >= 2 and morceaux[-2] == "retrospective" \
                    and len(morceaux[-1]) == 4 and morceaux[-1].isdigit():
                years.add(int(morceaux[-1]))
    return sorted(years) or list(range(1946, 2027))


def parse_year_page(html):
    """Renvoie la liste des URL des films listés dans une année."""
    soup = BeautifulSoup(html, "html.parser")
    urls = []
    for a in soup.select(".section .list_item a.list_item__content__title"):
        href = a.get("href", "")
        if "/f/" in href and href not in urls:
            urls.append(href)
    return urls


# ---------------------------------------------------------------- film

def parse_people_list(soup, title):
    """Parse la liste sous un <h3> 'Crédits' ou 'Casting' -> [{nom, role, lien}]."""
    h3 = soup.find("h3", string=lambda s: s and clean(s).lower() == title.lower())
    if not h3:
        return []
    ul = h3.find_parent("div").find_next_sibling("ul")
    people = []
    for li in ul.find_all("li", recursive=False) if ul else []:
        strong = li.find("strong")
        a = strong.find("a") if strong else None
        name = clean(strong.get_text()) if strong else ""
        if strong:
            strong.extract()
        people.append({"nom": name, "role": clean(li.get_text()),
                       "lien": a.get("href", "") if a else ""})
    return people


def parse_film_page(html, url):
    soup = BeautifulSoup(html, "html.parser")
    film = {"url": url}

    header = soup.select_one(".entry-header__main")
    h1 = soup.find("h1", class_="entry-title")
    film["titre"] = clean(h1.get_text()) if h1 else ""
    film["realisateurs"] = [clean(e.get_text()) for e in header.select("[itemprop=director]")] if header else []

    # étiquettes sous le titre : année du festival + sélection(s)
    tags = [clean(s.get_text()) for s in soup.select(".entry-header__footer li span")]
    film["selections"] = [t for t in tags if not t.isdigit()]

    film["prix"] = [m["content"] for m in soup.select("meta[itemprop=award]")]

    summary = soup.select_one(".entry-summary")
    film["synopsis"] = clean(summary.get_text(" ")) if summary else ""

    # bloc "Réalisé par / Année de production / Pays"
    film["annee_production"] = film["pays"] = ""
    meta = next((d for d in soup.select("div.text-sm") if "Réalisé par" in d.get_text()
                 or "Année de production" in d.get_text()), None)
    if meta:
        # chaque info est sur sa propre ligne : "Année de production : 1976"
        for ligne in meta.get_text("\n").splitlines():
            if "Année de production" in ligne and ":" in ligne:
                valeur = ligne.split(":", 1)[1].strip()
                if valeur[:4].isdigit():
                    film["annee_production"] = valeur[:4]
        film["pays"] = ", ".join(clean(p.get_text()) for p in meta.select("[itemprop=countryOfOrigin]"))

    film["credits"] = parse_people_list(soup, "Crédits")
    film["casting"] = parse_people_list(soup, "Casting")

    # pages /p/... des réalisateurs : crédits "Réalisation", ou même nom que le réalisateur
    noms = {n.lower() for n in film["realisateurs"]}
    film["realisateurs_pages"] = []
    for p in film["credits"]:
        est_real = "Réalisation" in p["role"] or p["nom"].lower() in noms
        if est_real and p["lien"] and p["lien"] not in film["realisateurs_pages"]:
            film["realisateurs_pages"].append(p["lien"])
    return film


# ---------------------------------------------------------------- réalisateur

def parse_person_page(html, url):
    """Page /p/<slug>/ : nom + origine (pays écrit sous le nom)."""
    soup = BeautifulSoup(html, "html.parser")
    meta = soup.select_one(".entry-header__meta")
    h1 = meta.find("h1") if meta else None
    origine = meta.find("p") if meta else None
    return {"url": url,
            "nom": clean(h1.get_text()) if h1 else "",
            "origine": clean(origine.get_text()) if origine else ""}


# ---------------------------------------------------------------- sauvegarde

def load_jsonl(path):
    data = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                data[item["url"]] = item  # la dernière version d'une URL l'emporte
    return data


def scrape_all(urls, parse, out_path, label, args):
    """Scrape une liste d'URL en parallèle et ajoute chaque résultat au fichier .jsonl."""
    done = load_jsonl(out_path)
    todo = [u for u in urls if u not in done]
    print(f"\n{label} : {len(urls)} au total, {len(urls) - len(todo)} déjà en cache, "
          f"{len(todo)} à scraper\n")
    if not todo:
        return done

    lock = threading.Lock()

    def work(url):
        html = fetch(url, args.delay)
        return parse(html, url) if html else None

    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool, \
                out_path.open("a", encoding="utf-8") as out:
            futures = {pool.submit(work, u): u for u in todo}
            for i, fut in enumerate(as_completed(futures), 1):
                url = futures[fut]
                try:
                    item = fut.result()
                except Exception as e:  # une page bizarre ne doit pas tout arrêter
                    print(f"  !! erreur de parsing {url} : {e}")
                    continue
                if not item:
                    continue
                with lock:
                    out.write(json.dumps(item, ensure_ascii=False) + "\n")
                    out.flush()
                    done[url] = item
                extra = item.get("annee_production", item.get("origine", ""))
                print(f"[{label} {i}/{len(todo)}] {item.get('titre') or item.get('nom')} ({extra})")
    except KeyboardInterrupt:
        print("\nInterrompu - relance le script pour reprendre là où il s'est arrêté.")
        raise SystemExit(1)
    return done


def export(films, json_file, csv_file):
    json_file.write_text(json.dumps(films, ensure_ascii=False, indent=2), encoding="utf-8")

    cols = ["titre", "realisateurs", "origine_realisateurs", "annees_festival", "selections",
            "prix", "annee_production", "pays", "casting", "credits", "synopsis", "url"]
    with csv_file.open("w", newline="", encoding="utf-8-sig") as fh:  # utf-8-sig = OK dans Excel
        w = csv.DictWriter(fh, fieldnames=cols, delimiter=";")
        w.writeheader()
        for f in films:
            w.writerow({
                **{c: f.get(c, "") for c in cols},
                "realisateurs": " | ".join(f["realisateurs"]),
                "origine_realisateurs": " | ".join(f["origine_realisateurs"]),
                "annees_festival": " | ".join(map(str, f["annees_festival"])),
                "selections": " | ".join(f["selections"]),
                "prix": " | ".join(f["prix"]),
                "casting": " | ".join(
                    p["nom"] + (f" ({p['role']})" if p["role"] else "") for p in f["casting"]),
                "credits": " | ".join(f"{p['nom']} ({p['role']})" for p in f["credits"]),
            })


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Scraper rétrospective Festival de Cannes")
    ap.add_argument("--start", type=int, help="première année (défaut : toutes)")
    ap.add_argument("--end", type=int, help="dernière année (défaut : toutes)")
    ap.add_argument("--test", type=int, nargs="?", const=5, metavar="N",
                    help="mode test : seulement N films (5 par défaut), écrits dans donnees_test/")
    ap.add_argument("--workers", type=int, default=10, help="requêtes en parallèle")
    ap.add_argument("--delay", type=float, default=0.5, help="pause avant chaque requête (s)")
    args = ap.parse_args()

    # 0) où écrire ? Seul un scraping complet écrit dans donnees/ : un test ou un
    #    lancement limité à quelques années écrit dans donnees_test/, pour ne jamais
    #    écraser les données complètes.
    complet = args.test is None and args.start is None and args.end is None
    if args.test is not None:
        shutil.rmtree(TEST_DIR, ignore_errors=True)  # un test repart toujours de zéro
    dossier = DATA_DIR if complet else TEST_DIR
    fichiers = chemins(dossier)
    print(f"Mode {'complet' if complet else 'test'} : résultats dans {dossier.name}/")

    # 1) liste des films par année
    toutes = get_years(args.delay)
    if args.test is not None and args.start is None and args.end is None:
        toutes = toutes[-1:]  # par défaut, le test ne regarde que la dernière édition
    debut = args.start if args.start is not None else toutes[0]
    fin = args.end if args.end is not None else toutes[-1]
    years = [y for y in toutes if debut <= y <= fin]
    if not years:
        raise SystemExit(f"Aucune édition entre {debut} et {fin}.")
    print(f"{len(years)} années à traiter : {years[0]} -> {years[-1]}")
    annees = {}  # url du film -> [années où il apparaît]
    for year in years:
        html = fetch(YEAR_URL.format(year=year), args.delay)
        urls = parse_year_page(html) if html else []
        print(f"  {year} : {len(urls)} films")
        for u in urls:
            annees.setdefault(u, [])
            if year not in annees[u]:
                annees[u].append(year)

    if args.test is not None:  # mode test : on ne garde que les N premiers films
        annees = dict(list(annees.items())[:args.test])

    # 2) fiche de chaque film
    films_done = scrape_all(list(annees), parse_film_page, fichiers["films_cache"], "film", args)

    # 3) pages des réalisateurs (une seule fois par réalisateur)
    director_urls = []
    for u in annees:
        for p in films_done.get(u, {}).get("realisateurs_pages", []):
            if p not in director_urls:
                director_urls.append(p)
    directors = scrape_all(director_urls, parse_person_page, fichiers["realisateurs_cache"],
                           "réalisateur", args)

    # 4) export final
    films = []
    for url, years_list in annees.items():
        if url not in films_done:
            continue
        f = dict(films_done[url])
        f["annees_festival"] = years_list
        # une origine par réalisateur, dans le même ordre ("?" si le site ne l'indique pas)
        origines = [directors.get(p, {}).get("origine") or "?" for p in f["realisateurs_pages"]]
        f["origine_realisateurs"] = [] if set(origines) == {"?"} else origines
        films.append(f)
    films.sort(key=lambda f: (min(f["annees_festival"]), f["titre"]))
    export(films, fichiers["json"], fichiers["csv"])
    print(f"\n{len(films)} films exportés -> {dossier.name}/cannes_films.csv "
          f"et {dossier.name}/cannes_films.json")


if __name__ == "__main__":
    main()
