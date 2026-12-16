# Päivän Tiedot

Sama tieto tulee kahdesti päivässä sähköpostiin.

## Mitä sovellus tekee

- **Sähkön hinta** vartin tarkkuudella ja halvin aika kodin laitteille, saunalle ja auton lataukselle.
- **Keli**: liukkaus nyt ja lähitunteina.
- **Matka-arvio** autolla, pyörällä ja kävellen meno- ja paluumatkalle.
- **Sää ja pukeutuminen**: lumi-, räntä- ja vesisade erikseen sekä vaatetussuositus tuntuvan lämpötilan, tuulen ja sateen mukaan.
- **Kuukauden lämpötilat** verrattuna vuosien 1991–2020 normaaliin.
- **Tekoälyuutiset** aamun sähköpostikoosteessa.

## Teknologiat

- **Backend:** Python 3.13, FastAPI, SQLAlchemy, Alembic, PostgreSQL 17, APScheduler
- **Frontend:** React, TypeScript, Vite, omat SVG-kaaviot (d3-scale)
- **Testit ja laatu:** pytest, Vitest, Testing Library, Ruff, oxlint
- **Ajo:** Docker Compose, GitHub Actions
