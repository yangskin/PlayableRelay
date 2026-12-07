"""Check proposed Unreal package names against the starter conventions. No editor or disk writes."""
import argparse
import json
import re


PREFIX = dict(
    static_mesh="SM", skeletal_mesh="SK", skeleton="SKEL", physics_asset="PHYS", geometry_collection="GC",
    material="M", material_instance="MI", material_function="MF", texture="T",
    blueprint="BP", actor_component="AC", interface="BI", widget="WBP", animation_blueprint="ABP",
    data_asset="DA", data_table="DT", curve_table="CT", enum="E", structure="F",
    animation_sequence="AS", montage="AM", blend_space="BS", level_sequence="LS",
    niagara_system="FXS", niagara_emitter="FXE", niagara_function="FXF",
    sound_wave="SW", sound_cue="SC", map="L", level_instance="LI",
)
ROLES = ("BaseColor", "Normal", "ORM", "Emissive", "Opacity", "Mask",
         "Roughness", "Metallic", "AO", "Height", "UI", "Icon")


def check(kind, package, occupied):
    def issue(code, recovery):
        return dict(status="review", code=code, recovery=recovery, package=package)

    if kind not in PREFIX:
        return issue("UNKNOWN_KIND", "Use --list for the supported kinds or follow the project's own rule.")
    if not package or not re.fullmatch(r"/Game/(?:[A-Za-z][A-Za-z0-9_]*/)+[A-Za-z0-9_]+", package):
        return issue("PACKAGE_PATH", "Use /Game/Owner/Name with ASCII identifiers and no object suffix or extension.")
    if package.casefold() in {entry.casefold() for entry in occupied}:
        return issue("PACKAGE_OCCUPIED", "Inspect the existing package and redirectors before choosing reuse or a new name.")
    name = package.rsplit("/", 1)[1]
    prefix, *parts = name.split("_")
    if prefix != PREFIX[kind] or not parts:
        return issue("TYPE_PREFIX", f"Use {PREFIX[kind]}_ for a new {kind} under the default rules.")
    if kind == "texture":
        if len(parts) < 2 or parts[-1] not in ROLES:
            return issue("TEXTURE_ROLE", "End with a texture role from --list or document the local packing rule.")
        parts.pop()
    if not re.fullmatch("[A-Z][a-zA-Z0-9]*", parts[0]) or any(
            not re.fullmatch("[A-Z][a-zA-Z0-9]*|[0-9]{2,}", item) for item in parts[1:]):
        return issue("BASE_NAME", "Use PascalCase words and optional variant identifiers such as Oak_01.")
    if any(re.fullmatch(r"(?:final|copy|temp|v)[0-9]*", item, re.I) for item in parts):
        return issue("REVISION_LABEL", "Choose a design name and keep work revisions in version control.")
    return dict(status="passed", package=package, scope="proposal_only", nextAction="check_live_references")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--kind")
    parser.add_argument("--package")
    parser.add_argument("--occupied", action="append", default=[])
    args = parser.parse_args()
    if args.list:
        print(json.dumps(dict(prefixes=PREFIX, textureRoles=ROLES)))
    else:
        result = check(args.kind, args.package, args.occupied)
        print(json.dumps(result))
        raise SystemExit(0 if result["status"] == "passed" else 1)
