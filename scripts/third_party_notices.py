"""Write THIRD-PARTY-NOTICES.txt for the desktop app: the licence of every open-source package
that ships inside the installers (the Python engine and the Rust app shell).

Usage, from the repository root, with the build's Python environment active:
    python scripts/third_party_notices.py desktop/src-tauri/engine/THIRD-PARTY-NOTICES.txt

desktop/build_sidecar.sh runs it on every build, so the notices always match what is bundled.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import sysconfig
from importlib import metadata
from pathlib import Path

from packaging.markers import Marker  # installed with pip and PyInstaller

ROOT = Path(__file__).resolve().parent.parent
CARGO_DIR = ROOT / "desktop" / "src-tauri"
LICENCE_FILE = re.compile(r"^(licen[cs]e|copying|notice|authors)", re.I)
RULE = "=" * 78


def _name(req: str) -> str:
    return re.split(r"[\s;<>=!~\[(]", req.strip(), maxsplit=1)[0].lower().replace("_", "-")


def _extras(req: str) -> set[str]:
    m = re.search(r"\[([^\]]+)\]", req.split(";")[0])
    return {e.strip() for e in m.group(1).split(",")} if m else set()


def python_packages() -> list[metadata.Distribution]:
    """promise-keeper[all] and everything it pulls in, from the installed environment."""
    seen: dict[str, metadata.Distribution] = {}
    todo = [("promise-keeper", {"all"})]
    while todo:
        name, extras = todo.pop()
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        key = dist.metadata["Name"].lower().replace("_", "-")
        first = key not in seen
        seen[key] = dist
        for req in dist.requires or []:
            marker = req.split(";", 1)[1] if ";" in req else ""
            want = re.findall(r"extra\s*==\s*['\"]([^'\"]+)['\"]", marker)
            if want and not set(want) & extras:
                continue
            if marker and not want and not Marker(marker).evaluate():
                continue  # not for this platform or Python version
            dep = _name(req)
            if first or dep not in seen:
                todo.append((dep, _extras(req)))
    seen.pop("promise-keeper", None)
    return sorted(seen.values(), key=lambda d: d.metadata["Name"].lower())


def python_licence(dist: metadata.Distribution) -> tuple[str, list[str]]:
    md = dist.metadata
    spdx = md.get("License-Expression") or ""
    if not spdx:
        classifiers = [c.split("::")[-1].strip() for c in md.get_all("Classifier") or [] if c.startswith("License ::")]
        lic = (md.get("License") or "").strip()
        spdx = ", ".join(classifiers) or (lic if lic and "\n" not in lic and len(lic) < 80 else "see text")
    texts = []
    for f in dist.files or []:
        if LICENCE_FILE.match(Path(str(f)).name) and ("licenses" in str(f) or ".dist-info" in str(f)):
            try:
                texts.append(Path(dist.locate_file(f)).read_text(encoding="utf-8", errors="replace").strip())
            except OSError:
                pass
    if not texts and md.get("License") and "\n" in md["License"]:
        texts.append(md["License"].strip())
    return spdx, texts


def rust_packages() -> list[dict]:
    """Crates compiled into the app (normal dependencies for this computer's platform)."""
    host = subprocess.run(["rustc", "-vV"], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    triple = re.search(r"^host: (\S+)", host, re.M).group(1)
    meta = json.loads(subprocess.run(
        ["cargo", "metadata", "--format-version", "1", "--locked", "--filter-platform", triple],
        cwd=CARGO_DIR, capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    pkgs = {p["id"]: p for p in meta["packages"]}
    nodes = {n["id"]: n for n in meta["resolve"]["nodes"]}
    root = meta["resolve"]["root"]
    keep, todo = set(), [root]
    while todo:
        nid = todo.pop()
        for dep in nodes[nid]["deps"]:
            if any(k["kind"] is None for k in dep["dep_kinds"]) and dep["pkg"] not in keep:
                keep.add(dep["pkg"])
                todo.append(dep["pkg"])
    return sorted((pkgs[i] for i in keep), key=lambda p: (p["name"], p["version"]))


def rust_licence(pkg: dict) -> list[str]:
    folder = Path(pkg["manifest_path"]).parent
    texts = []
    for f in sorted(folder.iterdir()):
        if f.is_file() and LICENCE_FILE.match(f.name):
            texts.append(f"--- {f.name} ---\n" + f.read_text(encoding="utf-8", errors="replace").strip())
    return texts


def main(out: Path) -> None:
    lines = [
        "Promise Keeper - third-party notices",
        "",
        "Promise Keeper is MIT licensed (Copyright (c) 2026 AM GETVISION Limited). The installers",
        "also contain the open-source software listed below, each under its own licence, reproduced",
        "here as those licences require. Source: https://github.com/getvision-group/promise-keeper",
        "",
    ]
    stdlib = Path(sysconfig.get_paths()["stdlib"])
    py = f"Python {sys.version.split()[0]}"
    lines += [RULE, f"{py} (the Python runtime) - PSF-2.0", RULE]
    for cand in (stdlib / "LICENSE.txt", stdlib.parent / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE.txt"):
        if cand.is_file():
            lines.append(cand.read_text(encoding="utf-8", errors="replace").strip())
            break
    else:
        lines.append("Python Software Foundation License Version 2, https://docs.python.org/3/license.html")
    lines += ["", RULE,
              "PyInstaller bootloader - GPL-2.0-or-later WITH Bootloader-exception",
              RULE,
              "The engine is packaged with PyInstaller. Its bootloader is licensed under the GPL with an",
              "exception that allows it to be distributed with programs of any licence:",
              "https://github.com/pyinstaller/pyinstaller/blob/develop/COPYING.txt", ""]

    dists = python_packages()
    crates = rust_packages()
    for dist in dists:
        spdx, texts = python_licence(dist)
        lines += [RULE, f"{dist.metadata['Name']} {dist.version} (Python) - {spdx}", RULE]
        lines += texts or [f"Licence: {spdx}. Full text: https://pypi.org/project/{dist.metadata['Name']}/"]
        lines.append("")
    for pkg in crates:
        lines += [RULE, f"{pkg['name']} {pkg['version']} (Rust) - {pkg.get('license') or 'see text'}", RULE]
        lines += rust_licence(pkg) or [
            f"Licence: {pkg.get('license')}. Full text: https://crates.io/crates/{pkg['name']}/{pkg['version']}"]
        lines.append("")

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"notices: {len(dists)} Python packages, {len(crates)} Rust crates -> {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "THIRD-PARTY-NOTICES.txt"))
