# S51DG HAM News

Statični slovenski HAM novičarski portal, posodobljen s pomočjo RSS, OpenAI API in GitHub Actions.

## Priprava
1. Repository secret `OPENAI_API_KEY` v Settings → Secrets and variables → Actions.
2. V Settings → Actions → General nastavi Workflow permissions na Read and write.
3. Po potrebi ročno sproži Actions → HAM news updater → Run workflow.
4. Objavi javne datoteke `index.html`, `assets/`, `archive/`, `news/` v Document Root cPanel poddomene. **Ne objavljaj `.git`, `.github`, `scripts` ali datotek z API ključi.**

## cPanel
Priporočeno: javni repo kloniraj v `~/repos/s51dg-ham-news` (zunaj Document Root) in z `rsync` kopiraj samo javne datoteke. Primer ukazov je v `deploy-cpanel.sh`.

GitHub Actions se zažene vsak dan in ob sobotah izdela arhiv. API se zaračunava ločeno od ChatGPT. Če OpenAI ni na voljo, je mogoč prikaz izvirnih RSS opisov. Novice so informativne; preverjaj vire.
## Izvirne slovenske novice

Uredi `content/local-news.json` (UTF-8). Vsak zapis ima:
- `id`: trajni, unikatni slug (male črke ASCII, številke, vezaji; ne spreminjaj po objavi);
- `date`: datum objave YYYY-MM-DD (UTC; prihodnji zapisi se še ne objavijo);
- `title`, `summary`, `author`: naslov, povzetek in podpis;
- `body`: seznam odstavkov v navadnem besedilu (HTML ni dovoljen kot označevalni jezik);
- `sources`: seznam objektov `{"label": "...", "url": "https://..."}`.

Primer je prispevek o T2SLO. JSON je uredniški vir, ne rezultat generatorja.
Vsi objavljeni lokalni članki se združijo z največ 35 novicami RSS in
razvrstijo po datumu; lokalni imajo prednost pri enakem datumu. Samo
RSS gre v prevajalnik. Članki so dostopni na `news/articles/<id>.html`,
tudi iz sobotnega arhiva. Kot doslej arhiv predstavlja posnetek naslovnice
na dan izdelave, zato se starejše lokalne novice lahko ponovijo v več
tedenskih pregledih. Vsak dan se ponovno izdela članek iz vira, arhivskih
HTML datotek drugih datumov pa generator ne spreminja. Ne briši objavljenih
ID-jev ali generiranih strani, če želiš ohraniti stare arhivske povezave.

Pred objavo:

```bash
python -m unittest discover -s tests -v
python scripts/generate.py
# Samo kadar želiš tudi tedenski posnetek:
WEEKLY=1 python scripts/generate.py
```

GitHub Actions izvede teste pred generiranjem in v commit vključi tudi
`news/articles/`. Obstoječi cPanel skript že kopira celotno javno mapo
`news/`; uredniške mape `content/` ne kopiraj v Document Root.
