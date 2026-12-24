# 🌸 La vie en rose

Uniquement les bonnes nouvelles de l'actualité française.

<img width="1496" height="740" alt="Capture d’écran 2026-12-24 à 14 07 40" src="https://github.com/user-attachments/assets/50d2e382-4705-4a7d-9c2e-08e0e0bedc7d" />

Le pipeline `pipeline/la_vie_en_rose.py` enchaîne ces étapes :
1. Il récupère 16 flux RSS français (Le Monde, franceinfo, Ouest-France, Le Progrès et ses rubriques naissances et mariages, La Voix du Jura, Reporterre, Sciences et Avenir…).
2. Il trie chaque article avec un **LLM local via Ollama** (`mistral-nemo` par défaut), sans aucune API payante.
3. Il écrit `frontend/public/news.json`.
4. Il builde le front **Vue 3 + Vite**.
5. Il le déploie sur **Cloudflare Pages** avec wrangler.

## Installation (une fois)

```bash
brew install ollama && ollama serve &       # ou l'app Ollama
ollama pull mistral-nemo

python3 -m venv .venv && .venv/bin/pip install -r pipeline/requirements.txt
cd frontend && npm install && npx wrangler login && cd ..
```

Pour une exécution non interactive (cron), utilisez plutôt `CLOUDFLARE_API_TOKEN` et `CLOUDFLARE_ACCOUNT_ID`
à la place de `wrangler login`. Le token doit avoir la permission « Cloudflare Pages : Edit ».

## Utilisation

```bash
.venv/bin/python pipeline/la_vie_en_rose.py              # tout le pipeline, puis mise en prod
.venv/bin/python pipeline/la_vie_en_rose.py --no-deploy  # build local uniquement
.venv/bin/python pipeline/la_vie_en_rose.py --no-build   # JSON uniquement
cd frontend && npm run dev                               # prévisualiser le front
```

Le premier passage classe environ 450 articles (≈ 10-15 min sur un M1 Pro). Les passages suivants ne classent
que les nouveaux articles, car les verdicts sont mis en cache dans `pipeline/cache/`.

Réglages en haut du script : `FEEDS`, `MIN_SCORE` (7/10), `MAX_AGE_DAYS`, `MAX_ARTICLES`.
Variables d'environnement : `OLLAMA_MODEL`, `OLLAMA_HOST`, `CF_PAGES_PROJECT` (défaut `la-vie-en-rose`).

### Planifier (toutes les 3 h, par exemple)

```cron
0 */3 * * * cd ~/Developer/bonnes-nouvelles && .venv/bin/python pipeline/la_vie_en_rose.py >> pipeline/cron.log 2>&1
```
