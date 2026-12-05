# Obras em Portugal

Interactive map and charts showing building permits (licenciamento) and completed works in Portugal: new construction vs. renovation, by municipality (concelho), district and parish, 2002–2025. For the councils that publish open data, it also shows applications submitted, their outcomes (approved/rejected) and change-of-use applications.

## Run

```sh
cd web
python -m http.server 8765
# open http://127.0.0.1:8765/
```

The URL hash keeps the view state, e.g. `#ano=2024&ind=ren_share&un=pop&lang=en&concelho=1308`
(`un` = units: `abs`, `pop` per 1,000 residents, `dw` per 1,000 dwellings, `bld` per 1,000 residential buildings).
Language (PT/EN) and theme (light/dark) toggles sit top right and are remembered in the browser.

## Refresh the data

```sh
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python scripts/fetch_ine.py --refresh   # INE indicators (cached per year in data/raw/ine)
.venv/Scripts/python scripts/fetch_flatin.py          # applications submitted (flatin.pt)
.venv/Scripts/python scripts/fetch_municipal.py       # council open layers (status, change of use)
.venv/Scripts/python scripts/fetch_boundaries.py      # CAOP2025 boundaries -> web/data/municipios.topo.json
.venv/Scripts/python scripts/build_data.py            # -> web/data/*.json
```

Or run everything at once, with safety checks that restore the previous data if anything looks wrong:

```sh
.venv/Scripts/python scripts/refresh.py
```

## Hosting and automatic refresh

`.github/workflows/site.yml` publishes `web/` to **GitHub Pages** on every push to `main`. On the 5th of every month it also
refreshes the data, commits `web/data` if anything changed, and redeploys. You can trigger it by hand from the
**Actions** tab with **Run workflow**. One-time setup: **Settings → Pages → Source: GitHub Actions**.

## Licence of the data

INE, DGT (CAOP2025) and flatin.pt data are published under **CC BY 4.0**. This project aggregates, recombines and
simplifies them, and credits them in the page footer. Lisboa's and Porto's council datasets are **CC0**. The council map
layers of Matosinhos, Paredes, Lousã and Loulé state no licence. Only aggregated yearly counts are published from them,
and permission is being requested.

## Personal data

Some council layers publish personal data next to the planning fields: Lisboa publishes addresses (`MORADA`), and Loulé
publishes applicants' names (`REQ`, `TITULAR`), tax numbers (`NIF`) and technicians (`TEC`). None of it is downloaded:
`scripts/fetch_municipal.py` requests only an allow-list of categorical and date fields (plus the process number, used
to remove duplicates and join layers, which stays in `data/raw` and is never published), never requests geometry, keeps
only the value lists of requested fields, and refuses to run if an allow-list contains a field from its `FORBIDDEN` list.
`web/data` holds only yearly counts by category.

## Sources and coverage

| What | Source | Coverage |
|---|---|---|
| Licensed buildings by type of work (new, enlargement, alteration, reconstruction, demolition) | INE 0013242 | all 308 municipalities, 2002–2025 |
| Licensed buildings, new vs. renovation × housing vs. other use | INE 0013234 | municipalities and parishes, 2002–2025 |
| Completed buildings (same splits) | INE 0008330, 0008320 | municipalities, 2011–2025 (2024–25 estimates) |
| Dwellings licensed in new construction, by typology | INE 0013235 | municipalities, 2002–2025 |
| Applications submitted to the council | flatin.pt barometer | Lisboa, Porto, Matosinhos, Lousã (monthly); + Ovar, Póvoa de Varzim, Valongo, Gaia, Paredes (yearly) |
| Application outcomes | council open layers | Matosinhos, Paredes, Lousã |
| Applications by type of work, and whether a permit was issued | Lisboa open data (RJUE processes and permits since 2009, CC0) | Lisboa |
| Planning processes by type (works, prior notification, PIP, subdivision) | council open layer | Loulé |
| Permits issued by type of work and by use | Porto open data (yearly statistics since 2010, CC0) | Porto |
| Change of use (alteração de utilização) | council open layers | Matosinhos (with the new use), Paredes |
| Resident population (31 Dec) | INE 0000611 (2002–10), 0008273 (2011–20), 0012918 (2021–25) | municipalities |
| Housing stock: dwellings / residential buildings | INE 0000084 + 0014137 / 0000083 + 0014136 | municipalities, 2002–2022 |
| Foreign residents with a residence permit, by nationality (12 groups) | INE 0010247 (AIMA, formerly SEF) | municipalities, 2014–2023 |
| Boundaries | DGT CAOP2025 | all |

### Caveats

- INE counts **buildings**, while council data counts **processes**. The two can't be compared directly.
- INE doesn't publish rejected applications or changes of use. Its "destino" is the use *after* the work.
- Outcomes are each process's *current* state, grouped by year of entry. Recent years therefore show many pending processes.
- Matosinhos groups preliminary rejections and refusals together.
- Lisboa publishes no status: "no permit recorded" mixes pending, refused, withdrawn and permit-exempt applications.
- Loulé's layer maps processes for planning purposes, so it may not contain every process, and it has no decision field.
- Porto's counts are already aggregated by the council (initial permits, by year issued).
- Checked and not used: Cascais "Processos de Urbanismo" (dados.gov.pt link returns 404, data stops in 2024), the
  short-term-rental register API (returns nothing), ADENE energy certificates and Fundo Ambiental grants (no open data
  by municipality), and the Sintra and Seixal layers (internal, not public).
- Population has a series break in 2021 (estimates revised on the 2021 Census). Housing stock ends in 2022, so rates for 2023–2025 use the 2022 stock, and the app says so.
- Per-1,000 units apply to INE counts only. Council data stay absolute.
- Foreign residents count valid residence permits, not people: those awaiting regularisation are missing. INE's own
  population estimates by nationality (national only) are higher. The share uses the resident population of the same year.
- The council fetch requests only categorical fields (type, use, status, date). Names, tax numbers and addresses are never downloaded.
- Before publishing, check the licence/terms of flatin.pt and each council layer.
