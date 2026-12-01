#!/usr/bin/env python3
"""Expand Xcode build-setting references ($(VAR) / ${VAR}) in .entitlements
files, in place, using the target's real build settings.

Usage: expand-entitlements.py <project.xcodeproj> <target> <configuration> <file>...

Xcode expands these when it signs during a build. The workflow re-signs the
macOS app by hand with `codesign --entitlements <source file>`, which would
otherwise embed the literal text (e.g. "$(FF_APP_GROUP)"). Notarization lets
that through, but App Store Connect rejects it ("Invalid code signing
entitlements"). Exits non-zero if any reference cannot be resolved.
"""
import json
import re
import subprocess
import sys

project, target, config, *files = sys.argv[1:]
out = subprocess.run(
    ["xcodebuild", "-project", project, "-target", target, "-configuration", config,
     "-showBuildSettings", "-json"],
    check=True, capture_output=True, text=True,
).stdout
settings = json.loads(out)[0]["buildSettings"]
# Xcode fills AppIdentifierPrefix in at signing time ("<TEAM_ID>."); it is not
# a build setting, so derive it the same way.
if "AppIdentifierPrefix" not in settings and settings.get("DEVELOPMENT_TEAM"):
    settings["AppIdentifierPrefix"] = settings["DEVELOPMENT_TEAM"] + "."

ref = re.compile(r"\$[({]([A-Za-z_][A-Za-z0-9_]*)[)}]")
missing = set()


def sub(m):
    name = m.group(1)
    if name in settings:
        return settings[name]
    missing.add(name)
    return m.group(0)


for path in files:
    text = open(path, encoding="utf-8").read()
    # Expand repeatedly: a setting's value can itself hold a reference.
    for _ in range(5):
        new = ref.sub(sub, text)
        if new == text:
            break
        text = new
    open(path, "w", encoding="utf-8").write(text)
    print(f"Expanded build settings in {path}")

if missing:
    print(f"::error::unresolved build settings in entitlements: {', '.join(sorted(missing))}")
    sys.exit(1)
