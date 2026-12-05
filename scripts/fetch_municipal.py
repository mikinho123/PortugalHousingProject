"""Download non-personal fields from municipal urban-management (gestão urbanística) open layers.

Only categorical/date fields are requested (process type, operation, use, status, dates), plus the process
number where it is needed to remove duplicates or join two layers (it stays in data/raw and is never published).
Names, tax numbers (NIF), addresses, building codes, free-text notes, technicians and geometry are never requested:
FORBIDDEN below is checked against every allow-list before anything is downloaded.
Raw records go to data/raw/municipal/<key>.json; aggregation happens in build_data.py.
Porto publishes ready-made yearly counts instead of a layer: that CSV goes to data/raw/municipal/porto.csv.
"""
import json
import pathlib
import time

import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "municipal"
HEADERS = {"User-Agent": "obras-pt data fetcher"}

# Fields that identify or locate people. Some layers publish them (Lisboa: MORADA; Loulé: REQ, NIF, TITULAR, TEC);
# they must never be requested. Matching is case-insensitive.
FORBIDDEN = {"morada", "endereco", "endereço", "cod_sig", "nif", "nipc", "req", "requerente", "titular", "nome",
             "tec", "tecnico", "técnico", "obs", "observacoes", "observações", "email", "telefone", "contacto"}

LAYERS = {
    "matosinhos": {
        "dtmn": "1308",
        "url": "https://infosig.cm-matosinhos.pt/server/rest/services/URBANISMO/URBAN_ArquivoDigitalProcessos/MapServer/0",
        "fields": ["OBJECTID", "NProc", "TipoProcesso", "TipoOperacaoUrb", "Usos", "DataEntrada", "Etiqueta"],
    },
    "lousa": {
        "dtmn": "0607",
        "url": "https://sig.cm-lousa.pt/arcgis/rest/services/GestaoProcessosUrbanisticos/GestaoProcessos/MapServer/3",
        "fields": ["objectid", "nprocesso", "dataentrada", "ano", "tipoconstrucao", "tipodeutilizacao", "procedimento", "estado"],
    },
    "paredes": {
        "dtmn": "1310",
        "url": "https://sig.cm-paredes.pt/server/rest/services/Servicos/AGS_GestaoUrbanistica/MapServer/1",
        "fields": ["OBJECTID", "IDProcesso", "Medidata", "Estado_Processo", "Tipo_Operacao_Urbanistica_1", "Utilização_1",
                   "Tipo_Operacao_Urbanistica_2", "Utilização_2"],
    },
    # Lisboa (CC0): applications under the RJUE since 2009 (layer 1) and permits issued (layer 0).
    "lisboa_processos": {
        "dtmn": "1106",
        "url": "https://services.arcgis.com/1dSrzEWVQn5kHHyK/arcgis/rest/services/AlvarasObras/FeatureServer/1",
        "fields": ["OBJECTID", "N_PROCESSO", "DATA_ENTRADA", "OP_URBANISTICA"],
    },
    "lisboa_alvaras": {
        "dtmn": "1106",
        "url": "https://services.arcgis.com/1dSrzEWVQn5kHHyK/arcgis/rest/services/AlvarasObras/FeatureServer/0",
        "fields": ["OBJECTID", "N_PROCESSO", "DATA_ENTRADA", "DATA_ALVARA", "OP_URBANISTICA", "TIPO_ALVARA"],
    },
    # Loulé: georeferenced processes, prior information and prior notifications.
    "loule": {
        "dtmn": "0808",
        "url": "https://geoloule.cm-loule.pt/arcgisnprot/rest/services/Mobile/PUQNNE_vi/MapServer/15",
        "fields": ["OBJECTID", "PROCESSO", "TIPO_PROC", "ANO"],
    },
}

# Porto: yearly permit statistics (CC0), looked up by dataset name because the resource id changes on updates.
PORTO_CKAN = "https://dadosabertos.cm-porto.pt/api/3/action/package_show"
PORTO_DATASET = "estatisticas-anuais-do-licenciamento-urbanistico-do-municipio-do-porto-desde-2010"


def check_allow_lists():
    for key, cfg in LAYERS.items():
        bad = [f for f in cfg["fields"] if f.lower() in FORBIDDEN]
        if bad:
            raise SystemExit(f"{key}: personal-data fields in the allow-list: {bad}")


def get(url, params, tries=4):
    for attempt in range(tries):
        try:
            r = requests.post(url, data=params, headers=HEADERS, timeout=180)
            r.raise_for_status()
            d = r.json()
            if "error" in d:
                raise RuntimeError(d["error"])
            return d
        except Exception as e:
            if attempt == tries - 1:
                raise
            print(f"    retry ({e})")
            time.sleep(5 * (attempt + 1))


def fetch(key, cfg):
    meta = get(cfg["url"], {"f": "json"})
    domains = {f["name"]: {str(c["code"]): c["name"] for c in f["domain"]["codedValues"]}
               for f in meta.get("fields", []) if f.get("domain") and f["domain"].get("codedValues")
               and f["name"] in cfg["fields"]}  # only lists for requested fields (Loulé's TEC list holds names)
    ids = get(cfg["url"] + "/query", {"where": "1=1", "returnIdsOnly": "true", "f": "json"})
    oid_field = ids["objectIdFieldName"]
    oids = sorted(ids["objectIds"] or [])
    print(f"{key}: {len(oids)} records")
    rows = []
    for i in range(0, len(oids), 500):
        chunk = oids[i:i + 500]
        d = get(cfg["url"] + "/query", {
            "objectIds": ",".join(map(str, chunk)), "outFields": ",".join(cfg["fields"]),
            "returnGeometry": "false", "f": "json"})
        rows += [f["attributes"] for f in d["features"]]
        print(f"  {len(rows)}/{len(oids)}")
    # Belt and braces: keep only whitelisted fields.
    rows = [{k: r.get(k) for k in cfg["fields"]} for r in rows]
    out = {"key": key, "dtmn": cfg["dtmn"], "source_url": cfg["url"], "domains": domains,
           "fetched": time.strftime("%Y-%m-%d"), "rows": rows}
    (RAW / f"{key}.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")


def fetch_porto():
    r = requests.get(PORTO_CKAN, params={"id": PORTO_DATASET}, headers=HEADERS, timeout=60)
    r.raise_for_status()
    pkg = r.json()["result"]
    res = next(x for x in pkg["resources"] if (x.get("format") or "").upper() == "CSV")
    r = requests.get(res["url"], headers=HEADERS, timeout=120)
    r.raise_for_status()
    if r.content.lstrip()[:1] == b"<":
        raise RuntimeError("got an HTML page instead of the CSV")
    (RAW / "porto.csv").write_bytes(r.content)
    (RAW / "porto.meta.json").write_text(json.dumps({"source_url": f"https://dadosabertos.cm-porto.pt/dataset/{PORTO_DATASET}",
                                                     "modified": pkg.get("metadata_modified"), "fetched": time.strftime("%Y-%m-%d")}),
                                         encoding="utf-8")
    print(f"porto: {len(r.content)} bytes")


def main():
    check_allow_lists()
    RAW.mkdir(parents=True, exist_ok=True)
    for key, cfg in LAYERS.items():
        try:
            fetch(key, cfg)
        except Exception as e:
            print(f"!! {key} failed: {e}")
    try:
        fetch_porto()
    except Exception as e:
        print(f"!! porto failed: {e}")


if __name__ == "__main__":
    main()
