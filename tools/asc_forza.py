"""forza fürs iPhone: App-IDs (App + Widget) mit Fähigkeiten anlegen, falls sie fehlen, und den App-Eintrag prüfen. Idempotent."""
import json, os, sys, time, urllib.request, urllib.error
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


def bundle(ident, name, caps):
    got = call("GET", f"/v1/bundleIds?filter[identifier]={ident}&include=bundleIdCapabilities")
    hit = [b for b in got["data"] if b["attributes"]["identifier"] == ident]
    if hit:
        b = hit[0]; print(f"App-ID vorhanden: {ident}")
    else:
        b = call("POST", "/v1/bundleIds", {"data": {"type": "bundleIds", "attributes": {"identifier": ident, "name": name, "platform": "IOS"}}})["data"]
        print(f"App-ID angelegt: {ident}")
    have = {c["attributes"]["capabilityType"] for c in got.get("included", []) if c["type"] == "bundleIdCapabilities"} if hit else set()
    for cap in caps:
        if cap in have:
            continue
        try:
            call("POST", "/v1/bundleIdCapabilities", {"data": {"type": "bundleIdCapabilities", "attributes": {"capabilityType": cap},
                 "relationships": {"bundleId": {"data": {"type": "bundleIds", "id": b["id"]}}}}})
            print(f"  Fähigkeit eingeschaltet: {cap}")
        except urllib.error.HTTPError:
            print(f"  Fähigkeit {cap} konnte nicht eingeschaltet werden (siehe oben)")

bundle(BUNDLE, "forza", ["HEALTHKIT", "APP_GROUPS"])
bundle(BUNDLE + ".widget", "forza Widget", ["APP_GROUPS"])
apps = call("GET", f"/v1/apps?filter[bundleId]={BUNDLE}")["data"]
if apps:
    print(f"App-Eintrag in App Store Connect: {apps[0]['attributes']['name']} (id {apps[0]['id']})")
    open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a").write("app=yes\n")
else:
    print("::warning::Noch kein App-Eintrag in App Store Connect für de.theis.forza – TestFlight-Upload erst danach möglich.")
    open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a").write("app=no\n")
