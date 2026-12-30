"""Bundle the local setup skill in the standard expert and keep the lite expert separate."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from string import Template
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from package_client_skills import LISTING, ROOT, SOURCE as SKILL_SOURCE, prepare_skills

SOURCE = ROOT / "clients/workbuddy-expert"
OUTPUT = ROOT / "dist/experts"
INIT = ROOT / "dist/skills" / json.loads((SKILL_SOURCE / "release.json").read_bytes())["archive"]
CONFIG = ".codebuddy-plugin/plugin.json"


def lite_members(common, config, agent):
    version = LISTING["workbuddyVersion"]
    url = f"{LISTING['websiteURL']}/releases/download/clients-v{version}/playablerelay-workbuddy-{version}.zip"
    instructions = Template((SOURCE / "lite.md").read_text(encoding="utf-8")).substitute(
        version=version, url=url, digest=LISTING["workbuddySha256"])
    lite = dict(config)
    lite.pop("skills")
    members = common.copy()
    members[CONFIG] = (json.dumps(lite, ensure_ascii=False, indent=2) + "\n").encode()
    header, marker, _ = common[agent].partition(b"### WorkBuddy skill source\n")
    readme, section, _ = common["README.md"].partition("## 初始化技能\n".encode())
    if not marker or not section:
        raise ValueError("Missing expert setup section")
    header = header.replace(b'skills: ["playablerelay-start"]\n', b"", 1)
    members[agent] = header + marker + b"\n" + instructions.encode()
    members["README.md"] = readme + section + f"\n轻量版使用独立的[「虚幻游戏开发」技能 {version}]({url})。\n".encode()
    return members


def build(output=OUTPUT, init_archive=INIT):
    _, skill, _ = prepare_skills(init_archive)
    config = json.loads((SOURCE / CONFIG).read_text(encoding="utf-8"))
    agent = config["agents"][0].removeprefix("./")
    avatar = config["avatar"]
    common = {name: (SOURCE / name).read_text(encoding="utf-8").encode()
              for name in (CONFIG, agent, "README.md")}
    common[avatar] = (SOURCE / avatar).read_bytes()
    output.mkdir(parents=True, exist_ok=True)
    artifacts = []
    for suffix in ("", "-lite"):
        if suffix:
            members = lite_members(common, config, agent)
        else:
            members = {**common, **{f"skills/{name}": data for name, data in skill.items()}}
        path = output / f"playablerelay-workbuddy-expert-{config['version']}{suffix}.zip"
        buf = BytesIO()
        with ZipFile(buf, "w") as bundle:
            for name, data in sorted(members.items()):
                entry = ZipInfo(f"{config['name']}/{name}")
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                bundle.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
        path.write_bytes(buf.getvalue())
        artifacts.append(path)
    checksums = "".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in artifacts)
    (output / "SHA256SUMS").write_bytes(checksums.encode("ascii"))
    return artifacts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-archive", type=Path, default=INIT)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    for path in build(args.output_dir, args.init_archive):
        print(path, path.stat().st_size)
