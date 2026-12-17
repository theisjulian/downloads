"""Baut aus dem veröffentlichten Windows-Installer einer App ein MSIX-Paket für den Microsoft Store.

Das Programm im Paket ist genau das aus dem Release (aus dem Installer entpackt, unverändert).
Microsoft signiert das Paket nach der Store-Prüfung selbst.

Wichtig für die Daten: FileSystemWriteVirtualization ist aus. Die Store-Version liest und schreibt
denselben Ordner unter %APPDATA% wie die bisherige Version – nichts landet in einem versteckten
Paketordner, und beim Deinstallieren aus dem Store bleibt alles erhalten.
"""
import glob, json, os, shutil, subprocess, sys, urllib.request
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
APPS = json.load(open(os.path.join(HERE, "apps.json"), encoding="utf-8"))
ORDER = json.load(open(os.path.join(ROOT, "release", "store.json"), encoding="utf-8"))
OUT = os.path.join(ROOT, "store-out"); os.makedirs(OUT, exist_ok=True)
SEVENZIP = r"C:\Program Files\7-Zip\7z.exe"


def sdk_tool(name):
    hits = sorted(glob.glob(rf"C:\Program Files (x86)\Windows Kits\10\bin\10.*\x64\{name}"))
    if not hits:
        sys.exit(f"{name} nicht gefunden")
    return hits[-1]


def run(*cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def file_version(exe):
    ps = f"(Get-Item '{exe}').VersionInfo.ProductVersion"
    v = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.strip()
    parts = [int(p) for p in v.split(".")[:3] if p.isdigit()]
    while len(parts) < 3:
        parts.append(0)
    return ".".join(map(str, parts)) + ".0"   # Store verlangt die vierte Stelle = 0


def build(app, ident):
    cfg = APPS[app]
    work = os.path.join(ROOT, "store-work", app); shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    setup = os.path.join(work, cfg["setup"])
    url = f"https://github.com/theisjulian/downloads/releases/download/{cfg['tag']}/{cfg['setup']}"
    print("Lade", url, flush=True)
    urllib.request.urlretrieve(url, setup)

    raw = os.path.join(work, "raw")
    run(SEVENZIP, "x", "-y", f"-o{raw}", setup)
    exes = [p for p in glob.glob(os.path.join(raw, "**", cfg["exe"]), recursive=True)]
    if not exes:
        sys.exit(f"{cfg['exe']} nicht im Installer gefunden")
    appdir = os.path.dirname(exes[0])
    pkg = os.path.join(work, "pkg")
    shutil.copytree(appdir, pkg, ignore=shutil.ignore_patterns("$PLUGINSDIR", "Uninstall*.exe", "uninstall*.exe", "$R0"))
    for need in (cfg["exe"], "resources"):
        if not os.path.exists(os.path.join(pkg, need)):
            sys.exit(f"{need} fehlt im entpackten Programm")

    version = ident.get("version") or file_version(os.path.join(pkg, cfg["exe"]))
    shutil.copytree(os.path.join(HERE, app, "Assets"), os.path.join(pkg, "Assets"))

    display = escape(ident.get("displayName") or cfg["displayName"])
    manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
         xmlns:desktop6="http://schemas.microsoft.com/appx/manifest/desktop/windows10/6"
         IgnorableNamespaces="uap rescap desktop6">
  <Identity Name="{escape(ident['name'])}" Publisher="{escape(ident['publisher'])}" Version="{version}" ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>{display}</DisplayName>
    <PublisherDisplayName>{escape(ident.get('publisherDisplayName', 'theisapps'))}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
    <desktop6:FileSystemWriteVirtualization>disabled</desktop6:FileSystemWriteVirtualization>
    <desktop6:RegistryWriteVirtualization>disabled</desktop6:RegistryWriteVirtualization>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.18362.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources>
    <Resource Language="de-DE" />
  </Resources>
  <Applications>
    <Application Id="App" Executable="{cfg['exe']}" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="{display}" Description="{escape(cfg['description'])}"
          BackgroundColor="transparent" Square150x150Logo="Assets\\Square150x150Logo.png" Square44x44Logo="Assets\\Square44x44Logo.png">
        <uap:DefaultTile Wide310x150Logo="Assets\\Wide310x150Logo.png" />
      </uap:VisualElements>
    </Application>
  </Applications>
  <Capabilities>
    <rescap:Capability Name="runFullTrust" />
    <rescap:Capability Name="unvirtualizedResources" />
  </Capabilities>
</Package>
"""
    open(os.path.join(pkg, "AppxManifest.xml"), "w", encoding="utf-8").write(manifest)

    makepri, makeappx = sdk_tool("makepri.exe"), sdk_tool("makeappx.exe")
    pricfg = os.path.join(work, "priconfig.xml")
    run(makepri, "createconfig", "/cf", pricfg, "/dq", "de-DE", "/pv", "10.0.0", "/o")
    run(makepri, "new", "/pr", pkg, "/cf", pricfg, "/of", os.path.join(pkg, "resources.pri"), "/o")

    name = cfg["setup"].replace("-Windows-Setup.exe", "") + f"-Store-{version}.msix"
    out = os.path.join(OUT, name)
    run(makeappx, "pack", "/d", pkg, "/p", out, "/o")
    print(f"fertig: {name} ({os.path.getsize(out) // 1048576} MB)", flush=True)
    return out, version, ident


results = []
for app, ident in ORDER["apps"].items():
    results.append((app,) + build(app, ident))
json.dump([{"app": a, "file": os.path.basename(f), "version": v, "identity": i} for a, f, v, i in results],
          open(os.path.join(OUT, "ergebnis.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
