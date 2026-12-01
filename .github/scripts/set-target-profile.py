#!/usr/bin/env python3
"""Pin a provisioning profile on every build configuration of the Xcode
target(s) whose PRODUCT_BUNDLE_IDENTIFIER ends with a given suffix.

Usage: set-target-profile.py <project.pbxproj> <bundle-id-suffix> <profile-name>

Matches both literal ids (com.example.app.ShareExtension) and build-setting
forms ("$(FF_BUNDLE_ID).ShareExtension"). Exits non-zero when nothing matches,
so a renamed target fails here, loudly, instead of later in xcodebuild with
"requires a provisioning profile".
"""
import re
import sys

pbx_path, suffix, profile = sys.argv[1:4]
text = open(pbx_path, encoding="utf-8").read()

bundle_re = re.compile(
    r'^(?P<indent>\t*)PRODUCT_BUNDLE_IDENTIFIER = "?[^;\n]*'
    + re.escape(suffix)
    + r'"?;\n',
    re.M,
)
specifier_re = re.compile(r'^\t*PROVISIONING_PROFILE_SPECIFIER = [^;\n]*;\n', re.M)

count = 0


def pin(block: str) -> str:
    """Rewrite one buildSettings block if it belongs to the target."""
    global count
    m = bundle_re.search(block)
    if not m:
        return block
    count += 1
    # Drop any existing specifier first so re-runs stay idempotent.
    block = specifier_re.sub("", block)
    m = bundle_re.search(block)
    line = f'{m.group("indent")}PROVISIONING_PROFILE_SPECIFIER = "{profile}";\n'
    return block[: m.end()] + line + block[m.end():]


# Each buildSettings dict ends at the first "};" after it (values never contain it).
parts = re.split(r"(buildSettings = \{)", text)
for i in range(2, len(parts), 2):
    body, sep, rest = parts[i].partition("};")
    parts[i] = pin(body) + sep + rest
new_text = "".join(parts)

if count == 0:
    print(f"::error::no target with bundle id ending in '{suffix}' in {pbx_path}")
    sys.exit(1)

open(pbx_path, "w", encoding="utf-8").write(new_text)
print(f"Pinned profile on {count} build configuration(s) ending in '{suffix}'")
