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
Vsi objavljeni lokalni članki se združijo z največ 48 novicami RSS in
razvrstijo po datumu; lokalni imajo prednost pri enakem datumu. Tuji
RSS gre v prevajalnik; ZRS (tudi dogodkov) in lastnih prispevkov ne prevajamo. Članki so dostopni na `news/articles/<id>.html`,
tudi iz sobotnega arhiva. Razdelek `news/` prikazuje lastne slovenske prispevke in RSS novice ZRS. Kot doslej arhiv predstavlja posnetek naslovnice
na dan izdelave, zato se starejše lokalne novice lahko ponovijo v več
tedenskih pregledih. Vsak dan se ponovno izdela članek iz vira, vsebina starejših arhivskih
HTML datotek ostane nespremenjena (enkratna dopolnitev s skripto za temo). Ne briši objavljenih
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
uporabne novice.

Za RSGB in SRS velja naslednja strategija (HTTPS in preverjanje TLS ostaneta
nespremenjena; dodatnih knjižnic ne potrebujemo):
- RSGB: najprej uradni pisni RSS. Ob izpadu ali neuporabnem odgovoru poskusi
  uradni [GB2RS podcast](https://rsgb.org/main/gb2rs/gb2rs-podcast/) na
  neodvisnem gostitelju: `https://feed.podbean.com/gb2rs/feed.xml`.
  Vključi največ en najnovejši datiran bilten, star največ 30 dni, in ohrani
  prejšnje pisne članke kot predpomnjene. Uspešen pisni RSS ponovno prevzame
  prednost. Podcast ni namenski vir Contest News.
- RSGB Contest News in SRS: pri omrežnem timeoutu ponovi isto zahtevo
  največ enkrat po 2 sekundah; pri napaki certifikata ali drugih napakah
  ne ponavlja. Če ne uspe, ohrani zadnje znane novice, če so še primerne.
  Naslova z `www` preusmerita na prvotni gostitelj in nista neodvisna rezerva.
  Ločeni uradni strani RSGB Contest Committee in SRS RadioSport nista
  vključeni kot nadomestilo: za prvo ni potrjen ustrezen RSS, druga pa je
  ob preverjanju 1. 1. 2027 vrnila le tekmovalno novico iz decembra 2025.
  Za ta vira ne uporabljamo neuradnih agregatorjev pod uradnim imenom.

Dnevniki ločijo uspeh primarnega vira, uspeh rezervnega vira, ponovni poskus
in uporabo predpomnjenih zapisov. Ob napaki OpenAI se uporabijo izvirni RSS naslovi in
povzetki. Slovenski prispevki se generirajo tudi, če ni nobenega delujočega
RSS vira ali OpenAI API-ja. Neveljaven uredniški JSON ostaja razlog za
ustavitev generatorja, da se ne objavijo nepopolni podatki.


## Razširjeni viri in izbor (v1.2)

Viri v `scripts/generate.py`:

- Slovenija: ZRS in koledar dogodkov ZRS.
- Regija: HRS (Hrvaška), SRS (Srbija), ZRHB (BiH). ARAuBiH in SRRS
  nista samodejno vključena, saj preverjeni RSS povezavi vračata napake.
- Mednarodno: IARU Region 1, ARRL (popravljene stare HTTP povezave), RSGB in njegov Contest News,
  This Week in Amateur Radio (agregator).
- DX: DX-World.
- Sateliti: AMSAT in ARISS (sporočila za javnost).
- Digitalno: APRS Foundation, Meshtastic (blog in izdaje firmware), Dire Wolf.
- Tehnika: Hackaday Ham Radio, DXZone, OnAllBands (vsebuje tudi POTA).
- SOTA: SOTA Reflector (forum skupnosti, ni uradno uredništvo).

Generator na naslovnici razvršča novice v vsebinske razdelke in prikazuje samo
neprazne kategorije. Izbere največ 48 RSS zapisov, praviloma največ pet na vir
(tri s foruma SOTA in dva tedenska pregleda RSGB Contest News), največ dva biltena ANS in največ en zapis brez datuma na vir.
Datirane novice so stare največ 30 dni, prihodnji datumi se izločijo;
za lastne članke omejitev ne velja. Vsak aktiven vir najprej dobi eno mesto in nato drugo, če ima dovolj svežih novic;
preostanek izbora se dopolni po svežini. Enaki URL-ji in prepoznane kopije naslovov
TWIAR se izločijo, prav tako umaknjene izdaje firmware. Razvrstitev po temi temelji
na viru in ključnih besedah naslova; ni odvisna od OpenAI. Starejši predpomnjeni
RSS zapisi po 30 dneh potečejo tudi ob daljšem izpadu vira.
Viri brez svežih novic se ne prikazujejo na silo. POTA je za zdaj vključena
prek tematskih objav drugih virov, ker neposrednega uradnega RSS nismo potrdili.

### Barvna tema

V navigaciji na vseh generiranih straneh je izbira Samodejno / Svetla / Temna.
Privzeto sledi sistemskim nastavitvam, izbira se shrani lokalno v brskalniku
(`localStorage`). Brez JavaScripta je prikaz še vedno prilagojen sistemski temi.
Nova datoteka `assets/theme.js` se objavi z obstoječim cPanel skriptom.
Za preizkus: `node tests/test_theme.js`.
