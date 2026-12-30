"""Bundle the WorkBuddy expert with its local setup skill."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from package_client_skills import ROOT, SOURCE as SKILL_SOURCE, prepare_skills

SOURCE = ROOT / "clients/workbuddy-expert"
OUTPUT = ROOT / "dist/experts"
INIT = ROOT / "dist/skills" / json.loads((SKILL_SOURCE / "release.json").read_bytes())["archive"]
CONFIG = ".codebuddy-plugin/plugin.json"


def build(output=OUTPUT, init_archive=INIT):
    _, skill, _ = prepare_skills(init_archive)
    config = json.loads((SOURCE / CONFIG).read_text(encoding="utf-8"))
    agent = config["agents"][0].removeprefix("./")
    avatar = config["avatar"]
    members = {name: (SOURCE / name).read_text(encoding="utf-8").encode()
               for name in (CONFIG, agent, "README.md")}
    members[avatar] = (SOURCE / avatar).read_bytes()
    members.update({f"skills/{name}": data for name, data in skill.items()})
    output.mkdir(parents=True, exist_ok=True)
    path = output / f"playablerelay-workbuddy-expert-{config['version']}.zip"
    buf = BytesIO()
    with ZipFile(buf, "w") as bundle:
        for name, data in sorted(members.items()):
            entry = ZipInfo(f"{config['name']}/{name}")
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            bundle.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    payload = buf.getvalue()
    path.write_bytes(payload)
    (output / "SHA256SUMS").write_bytes(f"{sha256(payload).hexdigest()}  {path.name}\n".encode("ascii"))
    return [path]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-archive", type=Path, default=INIT)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    for path in build(args.output_dir, args.init_archive):
        print(path, path.stat().st_size)
