# Päivän Tiedot

[![CI](https://github.com/santerilamsa/Vartti/actions/workflows/ci.yml/badge.svg)](https://github.com/santerilamsa/Vartti/actions/workflows/ci.yml)

Oululaisen arjen kojelauta: milloin sähkö on halvinta, onko tiellä liukasta ja millä kannattaa
lähteä. Sama tieto tulee kahdesti päivässä sähköpostiin.

![Päivän Tiedot -kojelauta: sähkön hinta, keli ja pyöräilyarvio](docs/screenshot.jpg)

## Mitä sovellus tekee

- **Sähkön hinta** vartin tarkkuudella ja halvin aika pyykeille, astianpesukoneelle, uunille,
  saunalle, auton lataukselle tai omalle laitteelle. Kestoa voi säätää, ja oman aloitusajan
  hintaa voi verrata halvimpaan.
- **Keli**: liukkaus nyt ja lähitunteina tiesääaseman mittausten ja tiesääennusteen perusteella.
- **Matka-arvio** autolla, pyörällä ja kävellen meno- ja paluumatkalle liukkauden, pakkasen,
  tuulen ja sateen mukaan. Kullakin kulkutavalla on omat rajansa. Rajapinnassa `GET /driving`,
  `GET /cycling` ja `GET /walking`.
- **Kuukauden lämpötilat** verrattuna vuosien 1991–2020 normaaliin.
- **Tekoälyuutiset** aamun koosteessa: viiden kiinnostavimman otsikko ja linkki viimeisiltä
  neljältä päivältä. Viidestä paikasta kaksi on varattu toimijoiden omille tiedotteille.
  Rajapinnassa `GET /news`.
- **Sähköpostikooste** GitHub Actionsin ajastamana, ilman omaa palvelinta.

## Teknologiat

- **Backend:** Python 3.13, FastAPI, SQLAlchemy, Alembic, PostgreSQL 17, APScheduler
- **Frontend:** React, TypeScript, Vite, omat SVG-kaaviot (d3-scale)
- **Testit ja laatu:** pytest, Vitest, Testing Library, Ruff, oxlint
- **Ajo:** Docker Compose, GitHub Actions

## Käynnistäminen

Tarvitset Dockerin ja Node.js:n (CI käyttää versiota 24).

```sh
docker compose up --build
```

Komento käynnistää tietokannan ja rajapinnan, ajaa migraatiot ja alkaa hakea tietoja.
Rajapinnan dokumentaatio on osoitteessa http://localhost:8000/docs.

Käyttöliittymä käynnistetään toisessa päätteessä:

```sh
npm --prefix web ci
npm --prefix web run dev
```

Avaa http://localhost:5173. Rajapinta-avaimia ei tarvita.

## Testit

Rajapinnan testit käyttävät oikeaa PostgreSQL-tietokantaa. Ilman muuttujaa
`HETKI_TEST_DATABASE_URL` tietokantaa vaativat testit ohitetaan.

```sh
docker compose up -d db
docker compose exec db createdb -U hetki hetki_test
pip install -e ".[dev]"
HETKI_TEST_DATABASE_URL=postgresql+psycopg://hetki:hetki@localhost:5432/hetki_test pytest
npm --prefix web test
```

PowerShellissä muuttuja asetetaan ennen `pytest`-komentoa: `$env:HETKI_TEST_DATABASE_URL = "..."`.

Halvimman jakson laskenta on tiedostossa
[`app/recommendations/windows.py`](app/recommendations/windows.py) ja sen testit tiedostossa
[`tests/test_cheapest_window.py`](tests/test_cheapest_window.py).

## Rakenne

| Kansio | Sisältö |
|---|---|
| `app/` | rajapinta, tiedonhaku, ajastin ja laskentasäännöt |
| `web/` | käyttöliittymä |
| `migrations/` | tietokannan migraatiot |
| `tests/` | backendin testit |

## Sähköpostikooste

[`digest.yml`](.github/workflows/digest.yml) lähettää koosteen noin klo 6.40 ja 16. Se tarvitsee
repositorion salaisuudet `VARTTI_SMTP_USER`, `VARTTI_SMTP_PASSWORD` ja `VARTTI_MAIL_TO`
(oletuksena Gmail ja sovellussalasana). Viestiä voi kokeilla lähettämättä komennolla
`python -m app.report --dry-run`.

## Mistä data tulee

| Tieto | Lähde |
|---|---|
| Pörssisähkön hinta | [spot-hinta.fi](https://spot-hinta.fi) |
| Sääennuste, havainnot ja ilmastonormaalit | [Ilmatieteen laitoksen avoin data](https://www.ilmatieteenlaitos.fi/avoin-data), CC BY 4.0 |
| Tiesää ja kelin ennuste | [Fintraffic / digitraffic.fi](https://www.digitraffic.fi), CC BY 4.0 |
| Tekoälyuutisten otsikot ja linkit | [OpenAI](https://openai.com/news), [Google DeepMind](https://deepmind.google/blog/), [Google AI](https://blog.google/technology/ai/), [Hugging Face](https://huggingface.co/blog) ja [Mistral AI](https://mistral.ai/news) (RSS) sekä [Hacker Newsin hakurajapinta](https://hn.algolia.com/api) |

Hinnat sisältävät arvonlisäveron, mutta eivät siirtomaksua eivätkä sähköyhtiön marginaalia.
Euromäärät ovat arvioita laitteen tyypillisen tehon mukaan. Liukkausarvio koskee ajorataa;
pyörätiet voivat olla liukkaampia.
