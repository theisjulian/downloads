"""Setzt Name, Untertitel, Beschreibung, Stichwörter und Werbetext von incastro. in App Store Connect."""
import json, os, time, urllib.request, urllib.error
import jwt

KEY_ID, ISSUER, P8 = os.environ["ASC_KEY_ID"], os.environ["ASC_ISSUER_ID"], os.environ["ASC_KEY_P8"]
API = "https://api.appstoreconnect.apple.com"
META = json.load(open(os.path.join(os.path.dirname(__file__), "incastro_store.json"), encoding="utf-8"))

def token():
    now = int(time.time())
    return jwt.encode({"iss": ISSUER, "iat": now, "exp": now + 1000, "aud": "appstoreconnect-v1"},
                      P8, algorithm="ES256", headers={"kid": KEY_ID, "typ": "JWT"})

def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": "Bearer " + token(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read(); return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        print(f"!! {method} {path} -> {e.code}\n{e.read().decode()[:1500]}"); return None

app = call("GET", "/v1/apps?filter[bundleId]=de.theis.incastro")["data"][0]; app_id = app["id"]
print("App", app_id, "Hauptsprache", app["attributes"]["primaryLocale"])

# 1) Name und Untertitel (App-Info, die noch bearbeitbar ist)
infos = call("GET", f"/v1/apps/{app_id}/appInfos")["data"]
info = next((i for i in infos if i["attributes"].get("appStoreState") in (None, "PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED")
             or i["attributes"].get("state") in ("PREPARE_FOR_SUBMISSION", None)), infos[0])
locs = {l["attributes"]["locale"]: l for l in call("GET", f"/v1/appInfos/{info['id']}/appInfoLocalizations")["data"]}
for loc, m in META.items():
    attrs = {"name": m["name"], "subtitle": m["subtitle"], "privacyPolicyUrl": "https://theisapps.de/datenschutz"}
    if loc in locs:
        r = call("PATCH", f"/v1/appInfoLocalizations/{locs[loc]['id']}", {"data": {"type": "appInfoLocalizations", "id": locs[loc]["id"], "attributes": attrs}})
    else:
        r = call("POST", "/v1/appInfoLocalizations", {"data": {"type": "appInfoLocalizations", "attributes": {"locale": loc, **attrs},
                 "relationships": {"appInfo": {"data": {"type": "appInfos", "id": info["id"]}}}}})
    print("Name/Untertitel", loc, "ok" if r is not None else "FEHLER")

# 2) Beschreibung, Stichwörter, Werbetext (Version in Vorbereitung)
vers = call("GET", f"/v1/apps/{app_id}/appStoreVersions?filter[platform]=IOS")["data"]
ver = next((v for v in vers if v["attributes"]["appStoreState"] in ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED")), None)
if not ver:
    print("Keine Version in Vorbereitung gefunden:", [(v["attributes"]["versionString"], v["attributes"]["appStoreState"]) for v in vers])
else:
    print("Version", ver["attributes"]["versionString"], ver["attributes"]["appStoreState"])
    vlocs = {l["attributes"]["locale"]: l for l in call("GET", f"/v1/appStoreVersions/{ver['id']}/appStoreVersionLocalizations")["data"]}
    for loc, m in META.items():
        attrs = {"description": m["description"], "keywords": m["keywords"], "promotionalText": m["promotionalText"],
                 "marketingUrl": "https://theisapps.de/incastro/", "supportUrl": "https://theisapps.de/kontakt/"}
        if loc in vlocs:
            r = call("PATCH", f"/v1/appStoreVersionLocalizations/{vlocs[loc]['id']}", {"data": {"type": "appStoreVersionLocalizations", "id": vlocs[loc]["id"], "attributes": attrs}})
        else:
            r = call("POST", "/v1/appStoreVersionLocalizations", {"data": {"type": "appStoreVersionLocalizations", "attributes": {"locale": loc, **attrs},
                     "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": ver["id"]}}}}})
        print("Texte", loc, "ok" if r is not None else "FEHLER")
print("Fertig.")
