#!/usr/bin/env python3
"""La vie en rose — pipeline de bonnes nouvelles.

1. Récupère les flux RSS de médias français.
2. Trie les articles avec un LLM local (Ollama) pour ne garder que les bonnes nouvelles.
3. Écrit le JSON consommé par le front Vue (frontend/public/news.json).
4. Build le front puis le déploie sur Cloudflare Pages.

Usage :
    python pipeline/la_vie_en_rose.py              # tout le pipeline
    python pipeline/la_vie_en_rose.py --no-deploy  # sans déploiement
    python pipeline/la_vie_en_rose.py --no-build   # uniquement le JSON

Variables d'environnement utiles :
    OLLAMA_MODEL           modèle Ollama (défaut : mistral-nemo)
    OLLAMA_HOST            URL d'Ollama (défaut : http://localhost:11434)
    CF_PAGES_PROJECT       nom du projet Cloudflare Pages (défaut : la-vie-en-rose)
    CLOUDFLARE_API_TOKEN   + CLOUDFLARE_ACCOUNT_ID, sinon `npx wrangler login` une fois
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import feedparser
import requests

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
OUTPUT_JSON = FRONTEND_DIR / "public" / "news.json"
CACHE_FILE = ROOT / "pipeline" / "cache" / "classified.json"

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "mistral-nemo")
CF_PAGES_PROJECT = os.environ.get("CF_PAGES_PROJECT", "la-vie-en-rose")

MAX_AGE_DAYS = 4          # âge max d'un article affiché
MIN_SCORE = 7             # score de positivité minimal (0-10)
MAX_ARTICLES = 200        # nombre max d'articles dans le JSON
USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) LaVieEnRose/1.0"

FEEDS = [
    ("Le Monde", "https://www.lemonde.fr/rss/une.xml"),
    ("franceinfo", "https://www.francetvinfo.fr/titres.rss"),
    ("Ouest-France", "https://www.ouest-france.fr/rss/une"),
    ("Le Progrès", "https://www.leprogres.fr/rss"),
    ("Le Progrès", "https://www.leprogres.fr/societe/naissance/rss"),
    ("Le Progrès", "https://www.leprogres.fr/societe/mariage/rss"),
    ("La Voix du Jura", "https://actu.fr/voix-du-jura/rss.xml"),
    ("20 Minutes", "https://www.20minutes.fr/feeds/rss-une.xml"),
    ("Le Figaro", "https://www.lefigaro.fr/rss/figaro_actualites.xml"),
    ("France 24", "https://www.france24.com/fr/rss"),
    ("RFI", "https://www.rfi.fr/fr/rss"),
    ("Sciences et Avenir", "https://www.sciencesetavenir.fr/rss.xml"),
    ("Futura", "https://www.futura-sciences.com/rss/actualites.xml"),
    ("Reporterre", "https://reporterre.net/spip.php?page=backend"),
    ("Numerama", "https://www.numerama.com/feed/"),
]

CATEGORIES = [
    "Science", "Santé", "Environnement", "Solidarité", "Bénévolat", "Société",
    "Culture", "Sport", "Tech", "Économie", "Animaux", "Insolite",
]

# Galeries hebdomadaires du Progrès : classées d'office, sans passer par le LLM.
CARNET_RUBRIQUES = [
    ("Naissances", re.compile(r"bébés nés", re.IGNORECASE), "Bienvenue aux nouveau-nés !"),
    ("Mariages", re.compile(r"se sont mariés|se sont dit « oui »", re.IGNORECASE), "Félicitations aux jeunes mariés !"),
]
CARNET_CATEGORIES = [category for category, _, _ in CARNET_RUBRIQUES]

SYSTEM_PROMPT = f"""Tu es l'éditeur en chef exigeant de « La vie en rose », un média qui ne publie QUE des bonnes nouvelles.
On te donne un article (titre + chapô). Évalue s'il annonce un FAIT concret, réellement positif et réjouissant.
Sois sévère : seuls 10 à 20 % des articles d'actualité méritent un score ≥ {MIN_SCORE}.

Bonne nouvelle (score 7 à 10) : découverte scientifique, progrès médical avéré, recul d'une maladie,
protection de la nature ou retour d'une espèce, initiative solidaire, engagement bénévole, acte héroïque, sauvetage réussi,
titre, médaille ou record sportif remporté, succès culturel, innovation utile, amélioration concrète de la vie
des gens, accord de paix, libération d'otages, baisse du chômage ou de la pauvreté, histoire touchante ou drôle.

PAS une bonne nouvelle (score 0 à 4) :
- faits divers, crimes, accidents, décès et hommages, guerres et opérations militaires, attentats, catastrophes ;
- politique : polémiques, propositions de loi, élections, chute d'un dirigeant, diplomatie, budgets ;
- religion : visites, messes, discours ;
- procès, grèves, hausses de prix, crises, défaites, menaces, risques, alertes ;
- simples annonces, projets, tentatives ou événements à venir dont le résultat n'est pas connu ;
- sport : interviews, déclarations, avant-matchs, transferts, contrats, compositions d'équipe ;
- articles neutres, pratiques ou de service (guides, agendas, « que voir », cartes, quiz, votes) ;
- publicités, bons plans, promotions, réductions, tests ou comparatifs de produits, horoscopes ;
- toute nouvelle « positive » qui cache un drame (ex. « la Bourse bondit après 2 000 licenciements »).

Catégorie « Bénévolat » : des gens qui donnent de leur temps, sans être payés, pour une bonne cause
(associations, maraudes, nettoyages de plages, soutien scolaire, pompiers volontaires…).
Réserve « Solidarité » aux dons, collectes, entraide et aides publiques ou d'entreprises.

Exemples :
- « Des tortues marines reviennent pondre en Méditerranée » → 9, Animaux
- « Un nouveau traitement guérit 90 % des enfants atteints de leucémie » → 10, Santé
- « À 82 ans, elle donne des cours de lecture bénévoles depuis 20 ans » → 8, Bénévolat
- « Les Bleues sacrées championnes d'Europe de volley » → 8, Sport
- « Mbappé : "On a retrouvé de l'envie" » → 3, Sport
- « Le robot aspirateur X perd 30 % chez Amazon » → 0, Tech
- « Le pape célèbre une messe devant 80 000 fidèles » → 3, Société
- « Les députés proposent une loi pour sortir des énergies fossiles » → 4, Environnement
- « Comment les drones déminent le front ukrainien » → 1, Tech

Réponds uniquement en JSON :
- "score" : entier de 0 à 10
- "categorie" : une valeur parmi {", ".join(CATEGORIES)}
- "pourquoi" : en français, une phrase courte (15 mots max) expliquant ce qui est réjouissant, ou "" si score < {MIN_SCORE}
"""

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "minimum": 0, "maximum": 10},
        "categorie": {"type": "string", "enum": CATEGORIES},  # sans les rubriques du carnet
        "pourquoi": {"type": "string"},
    },
    "required": ["score", "categorie", "pourquoi"],
}

# Écartés d'office, sans passer par le LLM : contenus commerciaux et formats sans intérêt.
EXCLUDE_PATTERN = re.compile(
    r"-\s?\d+\s?%|\bpromo|bons? plans?|\bsoldes\b|black friday|french days|prime day|chez amazon"
    r"|moins cher|prix (?:bas|cass|choc|défiant|mini|en baisse)|casse (?:le|son) prix|à moins de \d+\s?€"
    r"|\ben direct\b|🔴|\blive\b|horoscope|programme tv|\bquiz\b|nécrologie",
    re.IGNORECASE,
)
CLASSIFY_WORKERS = 4      # requêtes Ollama simultanées

log = logging.getLogger("la-vie-en-rose")


# --------------------------------------------------------------------------- RSS

def clean_text(raw: str, limit: int = 400) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + "…"
    return text


def extract_image(entry) -> str | None:
    for key in ("media_content", "media_thumbnail"):
        for media in entry.get(key) or []:
            url = media.get("url")
            if url and media.get("medium", "image") == "image":
                return url
    for link in entry.get("links") or []:
        if link.get("rel") == "enclosure" and link.get("type", "").startswith("image"):
            return link.get("href")
    match = re.search(r'<img[^>]+src="([^"]+)"', entry.get("summary", "") or "")
    return match.group(1) if match else None


def entry_date(entry) -> datetime:
    for key in ("published_parsed", "updated_parsed"):
        value = entry.get(key)
        if value:
            return datetime(*value[:6], tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def fetch_feed(source: str, url: str) -> list[dict]:
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
        resp.raise_for_status()
    except requests.RequestException as exc:
        log.warning("⚠️  %s : %s", source, exc)
        return []

    feed = feedparser.parse(resp.content)
    articles = []
    for entry in feed.entries:
        link = entry.get("link")
        title = clean_text(entry.get("title", ""), 300)
        if not link or not title:
            continue
        articles.append({
            "id": hashlib.sha1(link.encode()).hexdigest()[:16],
            "title": title,
            "summary": clean_text(entry.get("summary", "")),
            "link": link,
            "source": source,
            "image": extract_image(entry),
            "published": entry_date(entry).isoformat(),
        })
    log.info("📰 %-20s %3d articles", source, len(articles))
    return articles


def fetch_all() -> list[dict]:
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = pool.map(lambda f: fetch_feed(*f), FEEDS)

    cutoff = datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)
    seen_ids, articles = set(), []
    for article in (a for batch in results for a in batch):
        # L'id est dérivé du lien : on dédoublonne sur le lien, pas sur le titre
        # (les galeries de mariages ont le même titre chaque semaine).
        if article["id"] in seen_ids:
            continue
        if datetime.fromisoformat(article["published"]) < cutoff:
            continue
        seen_ids.add(article["id"])
        articles.append(article)
    return articles


# --------------------------------------------------------------------------- LLM

def ensure_ollama() -> None:
    try:
        tags = requests.get(f"{OLLAMA_HOST}/api/tags", timeout=5).json()
    except requests.RequestException:
        sys.exit(f"❌ Ollama ne répond pas sur {OLLAMA_HOST}. Lancez `ollama serve` (ou l'app Ollama).")
    names = {m["name"] for m in tags.get("models", [])}
    if OLLAMA_MODEL not in names and f"{OLLAMA_MODEL}:latest" not in names:
        sys.exit(f"❌ Modèle absent. Installez-le avec : ollama pull {OLLAMA_MODEL}")


def classify(article: dict) -> dict | None:
    prompt = f"Titre : {article['title']}\nChapô : {article['summary'] or '(aucun)'}\nSource : {article['source']}"
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "format": RESPONSE_SCHEMA,
        "stream": False,
        "keep_alive": "10m",
        "options": {"temperature": 0, "num_predict": 120},
    }
    try:
        resp = requests.post(f"{OLLAMA_HOST}/api/chat", json=payload, timeout=120)
        resp.raise_for_status()
        result = json.loads(resp.json()["message"]["content"])
        return {
            "score": max(0, min(10, int(result["score"]))),
            "category": result["categorie"] if result["categorie"] in CATEGORIES else "Société",
            "why": result.get("pourquoi", "").strip(),
        }
    except (requests.RequestException, KeyError, ValueError, TypeError) as exc:
        log.warning("⚠️  Classement impossible pour « %s » : %s", article["title"][:60], exc)
        return None


def load_cache() -> dict:
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    return {}


def save_cache(cache: dict) -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS + 3)).isoformat()
    cache = {k: v for k, v in cache.items() if v.get("published", "") >= cutoff}
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")


def carnet_verdict(article: dict) -> dict | None:
    for category, pattern, why in CARNET_RUBRIQUES:
        if pattern.search(article["title"]):
            return {"score": 10, "category": category, "why": why}
    return None


def select_good_news(articles: list[dict]) -> list[dict]:
    cache = load_cache()
    for article in articles:
        verdict = carnet_verdict(article)
        if verdict:
            cache[article["id"]] = {**article, **verdict}
    todo = [a for a in articles if a["id"] not in cache]
    already = len(articles) - len(todo)
    log.info("🤖 %d nouveaux articles à classer avec %s (%d déjà en cache)", len(todo), OLLAMA_MODEL, already)

    for article in [a for a in todo if EXCLUDE_PATTERN.search(f"{a['title']} {a['summary']}")]:
        cache[article["id"]] = {**article, "score": 0, "category": "Société", "why": "", "excluded": True}
    todo = [a for a in todo if a["id"] not in cache]
    log.info("🧹 %d écartés par le pré-filtre, %d envoyés au LLM", len(articles) - len(todo) - already, len(todo))

    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=CLASSIFY_WORKERS) as pool:
        for i, (article, verdict) in enumerate(zip(todo, pool.map(classify, todo)), 1):
            if verdict is None:
                continue
            cache[article["id"]] = {**article, **verdict}
            mark = "🌸" if verdict["score"] >= MIN_SCORE else "  "
            log.info("%s [%d/%d] %2d/10 %s", mark, i, len(todo), verdict["score"], article["title"][:90])
            if i % 20 == 0:
                save_cache(cache)
    save_cache(cache)
    if todo:
        log.info("⏱️  Classement terminé en %.0f s", time.monotonic() - started)

    # On repart du cache pour conserver les bonnes nouvelles des jours précédents
    # même si elles ont disparu des flux RSS (mais pas celles d'une source retirée de FEEDS).
    cutoff = (datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)).isoformat()
    sources = {source for source, _ in FEEDS}
    good = [a for a in cache.values()
            if a["score"] >= MIN_SCORE and a["published"] >= cutoff and a["source"] in sources]
    good.sort(key=lambda a: a["published"], reverse=True)
    return good[:MAX_ARTICLES]


# --------------------------------------------------------------------------- Front

def write_json(articles: list[dict]) -> None:
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "model": OLLAMA_MODEL,
        "categories": sorted({a["category"] for a in articles}, key=(CATEGORIES + CARNET_CATEGORIES).index),
        "articles": articles,
    }
    OUTPUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("💾 %d bonnes nouvelles écrites dans %s", len(articles), OUTPUT_JSON.relative_to(ROOT))


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    log.info("$ %s", " ".join(cmd))
    return subprocess.run(cmd, cwd=FRONTEND_DIR, check=True, **kwargs)


def build_front() -> None:
    if not shutil.which("npm"):
        sys.exit("❌ npm introuvable : installez Node.js.")
    if not (FRONTEND_DIR / "node_modules").exists():
        run(["npm", "install"])
    run(["npm", "run", "build"])


def deploy() -> None:
    wrangler = ["npx", "--no-install", "wrangler"]
    # Crée le projet Pages au premier déploiement (échoue sans conséquence s'il existe déjà).
    created = subprocess.run(
        [*wrangler, "pages", "project", "create", CF_PAGES_PROJECT, "--production-branch", "main"],
        cwd=FRONTEND_DIR, capture_output=True, text=True,
    )
    if created.returncode == 0:
        log.info("✨ Projet Cloudflare Pages « %s » créé", CF_PAGES_PROJECT)
    run([*wrangler, "pages", "deploy", "dist",
         "--project-name", CF_PAGES_PROJECT, "--branch", "main", "--commit-dirty=true"])
    log.info("🚀 Déployé sur https://%s.pages.dev", CF_PAGES_PROJECT)


# --------------------------------------------------------------------------- Main

def main() -> None:
    parser = argparse.ArgumentParser(description="La vie en rose : pipeline de bonnes nouvelles")
    parser.add_argument("--no-build", action="store_true", help="ne pas builder le front (implique --no-deploy)")
    parser.add_argument("--no-deploy", action="store_true", help="ne pas déployer sur Cloudflare Pages")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(message)s", datefmt="%H:%M:%S")

    ensure_ollama()
    articles = fetch_all()
    log.info("📚 %d articles uniques de moins de %d jours", len(articles), MAX_AGE_DAYS)
    write_json(select_good_news(articles))

    if args.no_build:
        return
    build_front()
    if not args.no_deploy:
        deploy()


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f"❌ Commande en échec ({exc.returncode}) : {' '.join(exc.cmd)}")
    except KeyboardInterrupt:
        sys.exit("\nInterrompu.")
