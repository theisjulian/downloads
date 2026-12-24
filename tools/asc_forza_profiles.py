"""forza fürs iPhone: App-Store-Profile (App + Widget) zum vorhandenen Verteilungszertifikat erzeugen. Aufruf: asc_forza_profiles.py <Seriennummer>"""
import json, os, sys, time, urllib.request, urllib.error, urllib.parse
import jwt  # PyJWT

KEY_ID, ISSUER, P8 = os.environ["ASC_KEY_ID"], os.environ["ASC_ISSUER_ID"], os.environ["ASC_KEY_P8"]
BUNDLE = "de.theis.forza"
API = "https://api.appstoreconnect.apple.com"

def token():
    now = int(time.time())
    return jwt.encode({"iss": ISSUER, "iat": now, "exp": now + 1000, "aud": "appstoreconnect-v1"},
                      P8, algorithm="ES256", headers={"kid": KEY_ID, "typ": "JWT"})

def call(method, path, body=None, ok_missing=False):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": "Bearer " + token(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        txt = e.read().decode()
        if ok_missing and e.code == 404:
            return None
        print(f"!! {method} {path} -> {e.code}\n{txt}")
        raise


import base64, pathlib
serial = sys.argv[1].upper().lstrip("0")
certs = call("GET", "/v1/certificates?limit=200")["data"]
cert = next((c for c in certs if c["attributes"].get("serialNumber", "").upper().lstrip("0") == serial
             and c["attributes"].get("certificateType") in ("DISTRIBUTION", "IOS_DISTRIBUTION")), None)
if not cert:
    print("::error::Verteilungszertifikat aus APPLE_DIST_P12 nicht im Konto gefunden. Vorhanden:",
          [(c["attributes"].get("certificateType"), c["attributes"].get("serialNumber")) for c in certs]); sys.exit(1)
print("Zertifikat:", cert["attributes"].get("name"), cert["attributes"].get("serialNumber"))
out = pathlib.Path.home() / "Library/MobileDevice/Provisioning Profiles"; out.mkdir(parents=True, exist_ok=True)
gh = open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a")
for ident, var in ((BUNDLE, "app"), (BUNDLE + ".widget", "widget")):
    b = [x for x in call("GET", f"/v1/bundleIds?filter[identifier]={ident}")["data"] if x["attributes"]["identifier"] == ident][0]
    name = f"forza AppStore {ident}"
    for old in call("GET", f"/v1/profiles?filter[name]={urllib.parse.quote(name)}")["data"]:
        call("DELETE", f"/v1/profiles/{old['id']}")
    p = call("POST", "/v1/profiles", {"data": {"type": "profiles", "attributes": {"name": name, "profileType": "IOS_APP_STORE"},
             "relationships": {"bundleId": {"data": {"type": "bundleIds", "id": b["id"]}},
                               "certificates": {"data": [{"type": "certificates", "id": cert["id"]}]}}}})["data"]["attributes"]
    (out / f"{p['uuid']}.mobileprovision").write_bytes(base64.b64decode(p["profileContent"]))
    print(f"Profil erzeugt: {name} ({p['uuid']})")
    gh.write(f"{var}={name}\n")
