"""Package the WorkBuddy expert with the published skill or for on-demand installation."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "clients/workbuddy-expert"
OUTPUT = ROOT / "dist/experts"
CLIENT = ROOT / "dist/clients/playablerelay-workbuddy-1.0.16.zip"
CLIENT_SHA = "3cead96a1e7b52a7372efac56a801ad5914c61799a839668ff0e9987e7801f89"
CONFIG = ".codebuddy-plugin/plugin.json"


def build(output=OUTPUT):
    listing = json.loads((SOURCE.parent / "marketplace.json").read_text(encoding="utf-8"))
    version = listing["workbuddyVersion"]
    if CLIENT.name != f"playablerelay-workbuddy-{version}.zip":
        raise ValueError(f"Update the expert's pinned WorkBuddy skill to {version}")
    client = CLIENT.read_bytes()
    if sha256(client).hexdigest() != CLIENT_SHA:
        raise ValueError(f"Expected {CLIENT.name} with SHA-256 {CLIENT_SHA}")
    config = json.loads((SOURCE / CONFIG).read_text(encoding="utf-8"))
    agent = config["agents"][0].removeprefix("./")
    avatar = config["avatar"]
    common = {name: (SOURCE / name).read_text(encoding="utf-8").encode()
              for name in (CONFIG, agent, "README.md")}
    url = f"{listing['websiteURL']}/releases/download/clients-v{version}/{CLIENT.name}"
    for path in (SOURCE / agent, SOURCE / "README.md", ROOT / "INSTALL.md"):
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if url in line]
        if not lines or (path != SOURCE / "README.md" and not any(CLIENT_SHA in line for line in lines)):
            raise ValueError(f"Check the WorkBuddy {version} download and SHA-256 in {path}")
    common[avatar] = (SOURCE / avatar).read_bytes()
    output.mkdir(parents=True, exist_ok=True)
    artifacts = []
    for suffix in ("", "-lite"):
        members = common.copy()
        if suffix:
            # No unresolved preload when the user opts for on-demand installation.
            lite = dict(config)
            lite.pop("skills")
            members[CONFIG] = (json.dumps(lite, ensure_ascii=False, indent=2) + "\n").encode()
            members[agent] = members[agent].replace(b'skills: ["playablerelay-start"]\n', b"", 1)
        else:
            with ZipFile(BytesIO(client)) as skill:
                for name in skill.namelist():
                    members[f"skills/{name}"] = skill.read(name)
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
    for path in build():
        print(path, path.stat().st_size)
