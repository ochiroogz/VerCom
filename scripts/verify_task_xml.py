"""verify_task_xml.py — Smoke-check deploy/tasks XML templates.

Templates declare `encoding="UTF-16"` so Win Task Scheduler accepts them
once `05-wts-register.ps1` re-encodes to UTF-16 at registration time.
For developer-time parsing we just swap the declaration and check the
structure has the required Action / Trigger / Principal nodes.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

REQUIRED = (
    "{http://schemas.microsoft.com/windows/2004/02/mit/task}Triggers",
    "{http://schemas.microsoft.com/windows/2004/02/mit/task}Actions",
    "{http://schemas.microsoft.com/windows/2004/02/mit/task}Principals",
    "{http://schemas.microsoft.com/windows/2004/02/mit/task}Settings",
)


def main() -> int:
    bad = 0
    for f in sorted(Path("deploy/tasks").glob("*.xml.template")):
        text = f.read_text(encoding="utf-8")
        text = text.replace('encoding="UTF-16"', 'encoding="UTF-8"')
        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:
            print(f"[FAIL] {f.name}: {exc}")
            bad += 1
            continue
        missing = [
            tag.split("}")[-1] for tag in REQUIRED if root.find(tag) is None
        ]
        if missing:
            print(f"[FAIL] {f.name}: missing nodes {missing}")
            bad += 1
            continue
        # Pull task name (URI) and Exec command for visibility
        uri = root.find(
            "{http://schemas.microsoft.com/windows/2004/02/mit/task}"
            "RegistrationInfo/"
            "{http://schemas.microsoft.com/windows/2004/02/mit/task}URI"
        )
        cmd = root.find(
            "{http://schemas.microsoft.com/windows/2004/02/mit/task}Actions/"
            "{http://schemas.microsoft.com/windows/2004/02/mit/task}Exec/"
            "{http://schemas.microsoft.com/windows/2004/02/mit/task}Arguments"
        )
        print(
            f"[OK]   {f.name:<55} URI={uri.text if uri is not None else '?'}"
            f"  ARGS={cmd.text if cmd is not None else '?'}"
        )
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
