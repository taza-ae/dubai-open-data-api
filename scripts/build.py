#!/usr/bin/env python3
"""Build data/*.json, openapi.json and openapi.yaml from Taza's open tables.

    python3 scripts/build.py            read the source tables from GitHub
    python3 scripts/build.py --src DIR  read them from local clones in DIR (dubai-net-rental-yields, uae-eibor,
                                        dubai-property-rules, dubai-move-in-costs, makani, uae-validators)
    python3 scripts/build.py --check    build in memory and fail if a file in the repository differs

Nothing is estimated here: every value is copied from a source table, or is the answer of the makani and
uae-validators libraries to a sample input. Python 3.9+, standard library only.
"""
import argparse, csv, io, json, os, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = "https://raw.githubusercontent.com/taza-ae/{repo}/main/{path}"
REPO = "dubai-open-data-api"
BASE = "https://taza-ae.github.io/dubai-open-data-api/data"


def release_version():
    """The one version number of this repository: the `version` line of CITATION.cff. The OpenAPI description carries
    the same number, and so does the release tag."""
    with open(os.path.join(ROOT, "CITATION.cff"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("version:"):
                return line.split(":", 1)[1].strip().strip('"')
    sys.exit("CITATION.cff has no version line")


def credit(repo):
    return "Source: Taza (https://taza.ae), " + repo


def text(src, repo, path):
    if src:
        with open(os.path.join(src, repo, path), encoding="utf-8") as f:
            return f.read()
    req = urllib.request.Request(RAW.format(repo=repo, path=path), headers={"User-Agent": "dubai-open-data-api build"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def table(src, repo, path):
    return list(csv.DictReader(io.StringIO(text(src, repo, path))))


def num(v):
    if v is None or v == "":
        return None
    f = float(v)
    return int(f) if f.is_integer() and "." not in v else f


def yields(src):
    repo = "dubai-net-rental-yields"
    ints = ("rank_net", "rank_gross", "buildings", "sales", "rental_contracts")
    nums = ("gross_yield_pct", "net_yield_pct", "service_charge_drag_points", "service_charge_share_of_rent_pct",
            "service_charge_median_aed_sqft", "price_aed_sqft", "rent_aed_sqft")
    areas = []
    for r in table(src, repo, "data/areas.csv"):
        a = {"area": r["area"]}
        a.update({k: int(r[k]) for k in ints})
        a.update({k: float(r[k]) for k in nums})
        a["period"] = r["period"]
        a["taza_url"] = r["taza_url"]
        areas.append({k: a[k] for k in ("area", "rank_net", "rank_gross") + nums + ("buildings", "sales", "rental_contracts", "period", "taza_url")})
    city = []
    for r in table(src, repo, "data/city.csv"):
        c = {"scope": r["scope"]}
        for k in ("gross_yield_pct", "net_yield_pct", "service_charge_drag_points", "service_charge_share_of_rent_pct",
                  "price_aed_sqft", "rent_aed_sqft", "service_charge_aed_sqft"):
            c[k] = float(r[k])
        for k in ("buildings", "sales", "rental_contracts"):
            c[k] = int(r[k])
        c["period"] = r["period"]
        city.append(c)
    return {"count": len(areas), "license": "CC BY 4.0", "attribution": credit(repo),
            "source": "https://github.com/taza-ae/" + repo,
            "note": "Apartments in finished buildings, from registered sales, registered rental contracts and the "
                    "service-charge register of the Dubai Land Department. Net yield deducts the building service "
                    "charge only. The city rows cover more buildings than the 26 areas listed.",
            "city": city, "areas": areas}


def base_rate(src):
    repo = "uae-eibor"
    rates = []
    for r in table(src, repo, "data/base_rate.csv"):
        rates.append({"effective_date": r["effective_date"], "rate_pct": float(r["rate_pct"]),
                      "previous_rate_pct": num(r["previous_rate_pct"]) if r["previous_rate_pct"] else None,
                      "change_bp": int(float(r["change_bp"])) if r["change_bp"] else None,
                      "announced": r["announced"], "level_basis": r["level_basis"], "source_url": r["source_url"]})
    return {"count": len(rates), "latest_rate_pct": rates[-1]["rate_pct"], "latest_effective_date": rates[-1]["effective_date"],
            "license": "CC BY 4.0", "attribution": credit(repo), "source": "https://github.com/taza-ae/" + repo,
            "note": "The Base Rate of the Central Bank of the UAE: the first level on record and each change since, "
                    "each with its announcement.", "rates": rates}


RULES = [  # (id here, category, source repo, source file, id there, value as words)
    ("dld.transfer_fee", "purchase", "dubai-property-rules", "rules.csv", "dld.transfer_fee",
     "4% of the sale value, shared equally by seller and buyer unless they agree otherwise"),
    ("dld.mortgage_registration_fee", "purchase", "dubai-property-rules", "rules.csv", "dld.mortgage_registration_fee",
     "0.25% of the mortgage value"),
    ("golden_visa.property_threshold", "golden_visa", "dubai-property-rules", "rules.csv", "golden_visa.property_threshold",
     "AED 2,000,000 minimum property value"),
    ("ejari.registration_fee", "move_in", "dubai-property-rules", "rules.csv", "ejari.registration_fee",
     "AED 177.75 online (100 registration + 10 knowledge + 10 innovation + 55 service partner + 2.75 VAT); AED 220 at a trustee centre"),
    ("dewa.security_deposit", "move_in", "dubai-move-in-costs", "records.csv", "dewa.security_deposit",
     "AED 2,000 for a flat, AED 4,000 for a villa, refundable"),
    ("dewa.activation", "move_in", "dubai-move-in-costs", "records.csv", "dewa.activation",
     "AED 155 for a small meter (125 connection + 10 registration + 10 knowledge + 10 innovation), AED 330 for a large meter"),
    ("dm.housing_fee", "rent", "dubai-move-in-costs", "records.csv", "dm.housing_fee",
     "5% of the annual rent, billed in twelve monthly parts on the DEWA bill"),
    ("rent.change_notice", "rent", "dubai-property-rules", "rules.csv", "rent.change_notice",
     "90 days before the lease expires, for any change of its terms, the rent included"),
    ("rent.eviction_notice", "rent", "dubai-property-rules", "rules.csv", "rent.eviction_notice",
     "12 months before the date of eviction"),
    ("rent.increase_cap", "rent", "dubai-property-rules", "rules.csv", "rent.increase_cap",
     "No increase if the rent is up to 10% below the average for similar homes; up to 5% if 11 to 20% below; "
     "10% if 21 to 30% below; 15% if 31 to 40% below; 20% if more than 40% below"),
]


def rules(src):
    cache, out = {}, []
    for rid, cat, repo, path, sid, words in RULES:
        rows = cache.setdefault((repo, path), table(src, repo, path))
        hit = [r for r in rows if r["id"] == sid and not r.get("effective_to")]
        if len(hit) != 1:
            sys.exit("rule %s: %d rows in %s/%s" % (sid, len(hit), repo, path))
        r = hit[0]
        value = r["value"]
        try:
            value = json.loads(value)
        except ValueError:
            pass
        out.append({"id": rid, "category": cat, "title": r["title"], "value_text": words, "value": value, "unit": r["unit"],
                    "effective_from": r.get("effective_from") or None, "checked": r["checked"],
                    "source_urls": r["source_urls"].split(), "source_table": "https://github.com/taza-ae/%s/blob/main/%s" % (repo, path)})
    return {"count": len(out), "license": "CC BY 4.0", "attribution": credit("dubai-property-rules"),
            "source": "https://github.com/taza-ae/dubai-property-rules",
            "note": "Ten rules picked from dubai-property-rules and dubai-move-in-costs. value is the figure of the "
                    "source table; value_text says it in words. The full tables hold more rules, earlier versions and "
                    "the exact place in each source.", "rules": out}


def libs(src):
    if not src:
        sys.exit("The sample files are the answers of the makani and uae-validators libraries: pass --src DIR with "
                 "clones of both, or pip install makani uae-validators and pass --installed.")
    if src != "installed":
        sys.path[:0] = [os.path.join(src, "makani", "python", "src"), os.path.join(src, "uae-validators", "python", "src")]
    import makani, uae_validators
    return makani, uae_validators


def makani_samples(src):
    makani, _ = libs(src)
    enc = [("A point in Downtown Dubai", 25.1972, 55.2744),
           ("The first sample of Dubai Municipality's web-service manual", 25.2646373680001, 55.3121682890001),
           ("A point in Jebel Ali, in the western square BN", 25.025059, 55.002522)]
    encode = []
    for label, lat, lon in enc:
        n = makani.encode(lat, lon)
        d = makani.decode(n)
        encode.append({"label": label, "lat": lat, "lon": lon, "makani": n, "mgrs": d["mgrs"]})
    decode = []
    for n, note in (("26132 87899", None), ("30032 95320", None),
                    ("11054 43089", "Fits both Hatta (square DN) and the mainland desert 100 km to the west (square CN): both readings are returned, the mainland first.")):
        d = dict(makani.decode(n))
        d = {"makani": n, **d}
        if note:
            d["note"] = note
        decode.append(d)
    return {"license": "CC BY 4.0 (the library itself: MIT)", "attribution": credit("makani"), "source": "https://github.com/taza-ae/makani",
            "note": "Answers of the makani library (npm and PyPI) to sample inputs. This file is a fixed sample, not a "
                    "service: to convert your own numbers, install the library, which works offline.",
            "encode_samples": encode, "decode_samples": decode}


def validator_examples(src):
    _, u = libs(src)
    cases = [("iban", "validate_iban", "AE07 0331 2345 6789 0123 456"), ("trn", "validate_trn", "100012345300003"),
             ("trn", "validate_trn", "200012345300003"), ("emirates_id", "validate_emirates_id", "784-1945-1234567-0"),
             ("makani", "validate_makani", "26132 87899")]
    ex = [{"type": t, "function": f, "input": v, "result": getattr(u, f)(v)} for t, f, v in cases]
    return {"license": "CC BY 4.0 (the library itself: MIT)", "attribution": credit("uae-validators"), "source": "https://github.com/taza-ae/uae-validators",
            "note": "Answers of the uae-validators library (npm and PyPI) to sample inputs. The numbers are made up "
                    "for testing and belong to nobody. This file is a fixed sample, not a service.", "examples": ex}


# ------------------------------------------------------------------ the OpenAPI description
def schema(v):
    """A plain OpenAPI 3.0 schema that the given value satisfies."""
    if v is None:
        return {"type": "string", "nullable": True}
    if isinstance(v, bool):
        return {"type": "boolean"}
    if isinstance(v, int):
        return {"type": "integer"}
    if isinstance(v, float):
        return {"type": "number"}
    if isinstance(v, str):
        return {"type": "string"}
    if isinstance(v, list):
        return {"type": "array", "items": merge([schema(x) for x in v]) if v else {}}
    return {"type": "object", "properties": {k: schema(x) for k, x in v.items()}}


def merge(ss):
    types = {s.get("type") for s in ss}
    if types == {"object"}:
        keys = []
        for s in ss:
            keys += [k for k in s["properties"] if k not in keys]
        props = {k: merge([s["properties"][k] for s in ss if k in s["properties"]]) for k in keys}
        req = [k for k in keys if all(k in s["properties"] for s in ss)]
        out = {"type": "object", "properties": props}
        if req:
            out["required"] = req
        return out
    if types == {"array"}:
        return {"type": "array", "items": merge([s["items"] for s in ss if s["items"]] or [{}])}
    real = [s for s in ss if not s.get("nullable")]
    if not real:
        return ss[0]
    kinds = {s["type"] for s in real}
    if kinds <= {"integer", "number"}:
        out = {"type": "integer" if kinds == {"integer"} else "number"}
    elif len(kinds) == 1:
        out = dict(real[0])
    else:
        return {}                                   # mixed kinds (a figure or a small table): any JSON value
    if len(real) < len(ss):
        out["nullable"] = True
    return out


FILES = [  # (file, operationId, tag, schema name, summary, description)
    ("dubai-net-yields-2026.json", "getDubaiNetYields", "Rents and prices", "NetYields",
     "Rental yield of Dubai apartments, city and 26 areas",
     "Gross and net rental yield, median price, rent and service charge per sq ft, for the city by bedrooms and for 26 "
     "areas. Copied from dubai-net-rental-yields; the period is in each row."),
    ("uae-base-rate.json", "getUaeBaseRate", "Rents and prices", "BaseRate",
     "Base Rate of the Central Bank of the UAE, every level on record",
     "Each row is a level of the Base Rate with the day it took effect and the announcement. Copied from uae-eibor."),
    ("dubai-property-rules.json", "getDubaiPropertyRules", "Rules", "PropertyRules",
     "Ten Dubai property rules with their official sources",
     "Purchase fees, the Golden Visa threshold, Ejari and DEWA charges, the housing fee, notice periods and the cap on "
     "rent increases. Copied from dubai-property-rules and dubai-move-in-costs."),
    ("makani-samples.json", "getMakaniSamples", "Samples of the libraries", "MakaniSamples",
     "Sample answers of the makani library",
     "Makani numbers turned into coordinates and back, with the case of a number that fits two places. A fixed sample: "
     "the conversion itself is done by the makani library on your machine."),
    ("validators-examples.json", "getValidatorExamples", "Samples of the libraries", "ValidatorExamples",
     "Sample answers of the uae-validators library",
     "What the library answers for a sample IBAN, tax registration number, Emirates ID and Makani number. A fixed "
     "sample: the checks themselves are done by the uae-validators library on your machine."),
]


def openapi(data):
    paths, schemas = {}, {}
    for f, op, tag, name, summary, desc in FILES:
        schemas[name] = schema(data[f])
        paths["/" + f] = {"get": {"operationId": op, "tags": [tag], "summary": summary, "description": desc,
            "responses": {"200": {"description": "The whole file.", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/" + name}}}}}}}
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Dubai open data as JSON, by Taza",
            "version": release_version(),
            "description": "Five static JSON files with figures and rules about Dubai homes, served from GitHub Pages, and their "
                           "description for API tools. There is no hosted service behind this: every address returns a whole file, takes no "
                           "parameters and needs no key. Converting a Makani number or checking an Emirates ID, TRN or IBAN is done by the "
                           "open libraries makani and uae-validators (npm and PyPI), which run offline; two of the files show their answers "
                           "to sample inputs. Made by Taza (https://taza.ae), the best map of Dubai property: open, free, with AI chat. "
                           "Credit: Source: Taza (https://taza.ae), dubai-open-data-api. "
                           "Data CC BY 4.0, code and this description MIT.",
            "contact": {"name": "Taza", "url": "https://taza.ae/open-data/", "email": "info@taza.ae"},
            "license": {"name": "MIT", "url": "https://github.com/taza-ae/dubai-open-data-api/blob/main/LICENSE.md"},
        },
        "externalDocs": {"description": "All open data and tools from Taza", "url": "https://taza.ae/open-data/"},
        "servers": [{"url": BASE, "description": "Static files on GitHub Pages"}],
        "tags": [{"name": "Rents and prices", "description": "City and area figures from Taza's open tables."},
                 {"name": "Rules", "description": "Fees and rules, each with its official source."},
                 {"name": "Samples of the libraries", "description": "Fixed sample answers of the makani and uae-validators libraries."}],
        "paths": paths,
        "components": {"schemas": schemas},
    }


def yaml(v, ind=0):
    """A small YAML writer: strings are written as JSON strings, which YAML reads as they are."""
    pad = "  " * ind
    if isinstance(v, dict):
        if not v:
            return " {}\n"
        out = "\n" if ind else ""
        for k, x in v.items():
            key = k if k.replace("_", "").replace("-", "").isalnum() and not k.isdigit() else json.dumps(k)
            out += pad + key + ":" + yaml(x, ind + 1)
        return out
    if isinstance(v, list):
        if not v:
            return " []\n"
        out = "\n"
        for x in v:
            body = yaml(x, ind + 1)
            out += pad + "-" + (" " + body.lstrip() if body.startswith("\n") else body)
        return out
    return " " + json.dumps(v, ensure_ascii=False) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src", help="folder with local clones of the source repositories")
    ap.add_argument("--installed", action="store_true", help="use the installed makani and uae-validators packages")
    ap.add_argument("--check", action="store_true", help="fail if a file in the repository differs from a fresh build")
    a = ap.parse_args()
    lib = a.src or ("installed" if a.installed else None)
    data = {"dubai-net-yields-2026.json": yields(a.src), "uae-base-rate.json": base_rate(a.src),
            "dubai-property-rules.json": rules(a.src), "makani-samples.json": makani_samples(lib),
            "validators-examples.json": validator_examples(lib)}
    spec = openapi(data)
    files = {os.path.join("data", f): json.dumps(d, indent=2, ensure_ascii=False) + "\n" for f, d in data.items()}
    files["openapi.json"] = json.dumps(spec, indent=2, ensure_ascii=False) + "\n"
    files["openapi.yaml"] = "# Written by scripts/build.py; edit that file, not this one.\n" + yaml(spec)
    bad = 0
    for path, body in files.items():
        full = os.path.join(ROOT, path)
        if a.check:
            same = os.path.exists(full) and open(full, encoding="utf-8").read() == body
            print(("same     " if same else "DIFFERS  ") + path)
            bad += not same
        else:
            with open(full, "w", encoding="utf-8") as f:
                f.write(body)
            print("wrote", path)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
