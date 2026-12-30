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
- `body`: seznam besedilnih odstavkov ali strukturiranih blokov (glej spodaj; surovi HTML se ne izvaja);
- `sources`: seznam objektov `{"label": "...", "url": "https://..."}`.

Primer je prispevek o T2SLO. JSON je uredniški vir, ne rezultat generatorja.
Vsi objavljeni lokalni članki se združijo z največ 35 novicami RSS in
razvrstijo po datumu; lokalni imajo prednost pri enakem datumu. Samo
RSS gre v prevajalnik. Članki so dostopni na `news/articles/<id>.html`,
tudi iz sobotnega arhiva. Razdelek `news/` prikazuje samo slovenske novice. Kot doslej arhiv predstavlja posnetek naslovnice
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
`news/index.html` in `news/articles/`. Obstoječi cPanel skript že kopira celotno javno mapo
`news/`; uredniške mape `content/` ne kopiraj v Document Root.


### Struktura članka

Polje `body` podpira mešanje starih besedilnih odstavkov in blokov.
Primer (izmišljena vsebina):

```json
[
  "Uvodni odstavek.",
  {"type": "heading", "level": 2, "text": "Praktični preizkus"},
  {"type": "paragraph", "text": "Opis preizkusa."},
  {
    "type": "image",
    "src": "assets/articles/moj-clanek/postaja.webp",
    "alt": "Radijska postaja na mizi",
    "caption": "Fotografija: S51DG"
  },
  {
    "type": "table",
    "headers": ["Parameter", "Vrednost"],
    "rows": [["Strežnik", "slovenia.aprs2.net"], ["Vrata", "14580"]]
  },
  {"type": "code", "text": "host=slovenia.aprs2.net\nport=14580"}
]
```

- `heading`: raven 2 ali 3 (privzeto 2).
- `image`: shrani svojo fotografijo/posnetek zaslona v
  `assets/articles/<id>/<ime>.<končnica>` in jo dodaj v Git.
  Podprte končnice: PNG, JPG/JPEG, WebP, GIF, AVIF. Ime datoteke naj bo
  brez presledkov, `alt` je obvezen, `caption` ni obvezen. Generator
  zahteva obstoječo lokalno datoteko brez simbolnih povezav; zunanjih slik
  ne nalaga. Uporabi samo javno gradivo brez gesel, osebnih podatkov in
  drugih občutljivih informacij. Mapa assets je javna tudi pred datumom
  načrtovane objave članka. Slik ne briši, dokler so povezane iz člankov.
- `table`: vsaka vrstica mora imeti enako število celic kot glava; celice
  so besedilo.
- `code`: navadno besedilo, ohrani prelome vrstic; ni izvršljiva koda.

Slike se objavijo z že obstoječim cPanel prenosom celotne mape `assets/`.

### Izpadi zunanjih storitev

RSS zahteve imajo 15-sekundni omrežni timeout in omejitev velikosti 5 MiB.
Če posamezen vir odpove ali ne vrne uporabnih zapisov, generator prevzame
njegove zadnje znane zapise iz prejšnjega `news/latest.json` (če obstajajo),
jih označi z `cached: true` in ne prevaja znova. Če vir ponovno deluje,
se nadomestijo z novimi zapisi. Delno berljiv RSS lahko še vedno prispeva
uporabne novice. Ob napaki OpenAI se uporabijo izvirni RSS naslovi in
povzetki. Slovenski prispevki se generirajo tudi, če ni nobenega delujočega
RSS vira ali OpenAI API-ja. Neveljaven uredniški JSON ostaja razlog za
ustavitev generatorja, da se ne objavijo nepopolni podatki.
