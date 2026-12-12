"""Richtet Game Center für incastro. in App Store Connect ein (Bestenlisten). Idempotent."""
import json, os, sys, time, urllib.request, urllib.error
import jwt  # PyJWT

KEY_ID, ISSUER, P8 = os.environ["ASC_KEY_ID"], os.environ["ASC_ISSUER_ID"], os.environ["ASC_KEY_P8"]
BUNDLE = "de.theis.incastro"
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

app = call("GET", f"/v1/apps?filter[bundleId]={BUNDLE}")["data"][0]
app_id = app["id"]; print("App:", app_id, app["attributes"].get("name"), app["attributes"].get("primaryLocale"))
locale = app["attributes"].get("primaryLocale") or "de-DE"

gcd = call("GET", f"/v1/apps/{app_id}/gameCenterDetail", ok_missing=True)
if not gcd or not gcd.get("data"):
    gcd = call("POST", "/v1/gameCenterDetails",
               {"data": {"type": "gameCenterDetails", "relationships": {"app": {"data": {"type": "apps", "id": app_id}}}}})
    print("Game Center eingeschaltet")
gcd_id = gcd["data"]["id"]; print("Game Center Detail:", gcd_id)

existing = call("GET", f"/v1/gameCenterDetails/{gcd_id}/gameCenterLeaderboards?limit=50")["data"]
have = {lb["attributes"]["vendorIdentifier"]: lb["id"] for lb in existing}
print("Vorhanden:", list(have))

boards = [
    dict(vendor="incastro.punti.giorno", ref="Punti del giorno",
         attrs={"recurrenceStartDate": "2026-12-07T23:00:00Z", "recurrenceDuration": "PT24H", "recurrenceRule": "FREQ=DAILY;INTERVAL=1"},
         names={"de-DE": ("Punkte des Tages", " Punkte", " Punkt"), "it": ("Punti del giorno", " punti", " punto"),
                "en-US": ("Points of the day", " points", " point")}),
    dict(vendor="incastro.serie", ref="Serie", attrs={},
         names={"de-DE": ("Längste Serie", " Tage", " Tag"), "it": ("Serie più lunga", " giorni", " giorno"),
                "en-US": ("Longest streak", " days", " day")}),
]

for b in boards:
    lb_id = have.get(b["vendor"])
    if not lb_id:
        attrs = {"referenceName": b["ref"], "vendorIdentifier": b["vendor"], "defaultFormatter": "INTEGER",
                 "submissionType": "BEST_SCORE", "scoreSortType": "DESC"}
        attrs.update(b["attrs"])
        r = call("POST", "/v1/gameCenterLeaderboards", {"data": {"type": "gameCenterLeaderboards", "attributes": attrs,
                 "relationships": {"gameCenterDetail": {"data": {"type": "gameCenterDetails", "id": gcd_id}}}}})
        lb_id = r["data"]["id"]; print("Angelegt:", b["vendor"], lb_id)
    locs = call("GET", f"/v1/gameCenterLeaderboards/{lb_id}/localizations?limit=50")["data"]
    have_loc = {l["attributes"]["locale"] for l in locs}
    for loc, (name, suf, suf1) in b["names"].items():
        if loc in have_loc:
            continue
        try:
            call("POST", "/v1/gameCenterLeaderboardLocalizations", {"data": {"type": "gameCenterLeaderboardLocalizations",
                 "attributes": {"locale": loc, "name": name, "formatterSuffix": suf, "formatterSuffixSingular": suf1},
                 "relationships": {"gameCenterLeaderboard": {"data": {"type": "gameCenterLeaderboards", "id": lb_id}}}}})
            print("  Sprache", loc, "ok")
        except Exception:
            print("  Sprache", loc, "übersprungen")
print("Fertig.")
