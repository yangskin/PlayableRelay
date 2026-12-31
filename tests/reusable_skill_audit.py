"""Audit reusable Unreal skill text and, optionally, its release ZIP copy."""
import argparse
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SKILLS = {
    'unreal-asset-naming', 'unreal-audio-generation', 'unreal-model-generation', 'unreal-fab', 'unreal-ui-assembly',
    'unreal-asset-reimport', 'unreal-blueprint', 'unreal-cpp', 'unreal-editor', 'unreal-gameplay',
    'unreal-material', 'unreal-niagara', 'unreal-python', 'unreal-sdd',
    'unreal-validation', 'unreal-memory', 'unreal-visual-review', 'unreal-project-sync',
}
FORBIDDEN = re.compile(r'p111|crash!?crash!?|\bBLK\b|\bLJC\b|\bdonor\b|\bdrawbridge\b|吊桥|贪吃蛇', re.I)
PRIVATE = re.compile(r'\.codebuddy[\\/]skills|DeepSeekHarness|/Game/P\d{3}|[a-z]:[\\/]|https?://|\.uproject\b|RelaySeed|WBP_RelayStatus', re.I)
PORTABLE = {'unreal-ui-assembly', 'unreal-blueprint', 'unreal-cpp', 'unreal-gameplay'}
EXPECTED = {f'skills/{name}/SKILL.md' for name in SKILLS} | {
    'skills/unreal-asset-naming/references/locations.md',
    'skills/unreal-audio-generation/.gitignore',
    'skills/unreal-audio-generation/references/providers.md',
    'skills/unreal-audio-generation/references/production.md',
    'skills/unreal-audio-generation/references/unreal.md',
    'skills/unreal-audio-generation/scripts/audio.py',
    'skills/unreal-audio-generation/scripts/pcm.py',
    'skills/unreal-audio-generation/scripts/providers.py',
    'skills/unreal-asset-reimport/references/slots.md',
    'skills/unreal-asset-reimport/references/snapshot.md',
    'skills/unreal-asset-reimport/references/visuals.md',
    'skills/unreal-blueprint/references/defaults.md',
    'skills/unreal-blueprint/references/graphs.md',
    'skills/unreal-blueprint/references/widgets.md',
    'skills/unreal-cpp/references/diagnostics.md',
    'skills/unreal-cpp/references/lifetime.md',
    'skills/unreal-cpp/references/navigation.md',
    'skills/unreal-cpp/references/reflection.md',
    'skills/unreal-editor/references/diagnostics.md',
    'skills/unreal-editor/references/levels.md',
    'skills/unreal-gameplay/references/actions.md',
    'skills/unreal-gameplay/references/first-game.md',
    'skills/unreal-gameplay/references/ownership.md',
    'skills/unreal-memory/references/protocol.md',
    'skills/unreal-model-generation/references/assetcustoms.md',
    'skills/unreal-model-generation/references/blender.md',
    'skills/unreal-model-generation/references/cloud.md',
    'skills/unreal-model-generation/references/conversion.md',
    'skills/unreal-project-sync/references/restore.md',
    'skills/unreal-ui-assembly/references/bindings.md',
    'skills/unreal-asset-naming/scripts/check_asset_name.py',
    'skills/unreal-validation/references/play.md',
    'skills/unreal-gameplay/references/round-switch.md',
    'skills/unreal-gameplay/references/network-and-abilities.md',
    'skills/unreal-ui-assembly/references/reference-loop.md',
    'skills/unreal-ui-assembly/references/layout-and-input.md',
    'skills/unreal-ui-assembly/scripts/verify_frames.py',
    'skills/unreal-ui-assembly/scripts/verify_textures.py',
    'skills/unreal-model-generation/scripts/generate.py',
    'skills/unreal-model-generation/scripts/prepare.py',
    'skills/unreal-model-generation/scripts/pipeline.py',
    'skills/unreal-model-generation/scripts/blender_mcp.py',
    'skills/unreal-asset-reimport/scripts/assetcustoms.py',
    'skills/unreal-project-sync/scripts/sync-project.ps1',
    'skills/unreal-asset-reimport/.gitattributes',
    *(f'skills/unreal-asset-reimport/scripts/{name}.py' for name in (
        'animation_reimport', 'remap_imported_slots', 'snapshot_assets', 'static_mesh_reimport')),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--project', type=Path, help='Compare the installed portable skills in a new fixture.')
    args = parser.parse_args()
    paths = sorted(path for name in SKILLS for path in (ROOT / 'skills' / name).rglob('*')
                   if path.is_file() and not ('__pycache__' in path.parts and path.suffix == '.pyc')
                   and not (path.parent == ROOT / 'skills/unreal-audio-generation'
                            and path.name.lstrip('.').startswith('config.local.json')))
    names = {path.relative_to(ROOT).as_posix() for path in paths}
    assert names == EXPECTED, f'Unexpected or missing skill files: {sorted(names ^ EXPECTED)}'
    for rel in ('seed/AGENTS.md', 'seed/Design/Assets.md'):
        text = (ROOT / rel).read_text('utf-8')
        assert not FORBIDDEN.search(text), rel
        assert '.agents/skills/unreal-asset-naming/SKILL.md' in text, rel
    for name in ('seed/AGENTS.md', 'skills/playablerelay-init/SKILL.md', 'skills/playablerelay-deploy/SKILL.md',
                 'tools/dev_mcp_launcher.py', 'tools/dev_mcp_verify.py'):
        assert not re.search(r'[\u3400-\u9fff]', (ROOT / name).read_text('utf-8')), f'Untranslated bootstrap guidance: {name}'
    reached = set()
    for path in paths:
        content = path.read_text(encoding='utf-8')
        if path.suffix == '.md':
            assert not re.search(r'[\u3400-\u9fff]', content), f'Untranslated agent guidance: {path}'
        match = FORBIDDEN.search(content)
        assert not match, f'{path.relative_to(ROOT)}: project-specific term {match.group()}'
        rel = path.relative_to(ROOT)
        if rel.parts[1] in PORTABLE:
            assert not PRIVATE.search(content), f'Non-portable instructions: {rel}'
        if rel.parts[1] in SKILLS:
            if path.suffix == '.md':
                for target, anchor in re.findall(r'\]\((?!https?://)([^)#]+\.md)(?:#([^)]+))?\)', content):
                    linked = (path.parent / target).resolve().relative_to(ROOT).as_posix()
                    assert linked in EXPECTED, f'Unpackaged skill link in {rel}: {target}'
                    if path.name == 'SKILL.md':
                        reached.add(linked)
                    if anchor:
                        headings = re.findall(r'^#+ (.+)$', (ROOT / linked).read_text('utf-8'), re.M)
                        assert anchor in {h.lower().replace(' ', '-') for h in headings}, (rel, target, anchor)
            if args.project:
                installed = args.project / '.agents' / rel
                assert installed.read_bytes() == path.read_bytes(), installed
    missing = {f for f in EXPECTED if '/references/' in f} - reached
    assert not missing, f'Unreachable references: {missing}'
    if args.archive:
        with ZipFile(args.archive) as archive:
            sync_modules = {f'skills/unreal-project-sync/scripts/{name}':
                            ROOT / 'clients/playablerelay-start/scripts' / name
                            for name in ('git-transfer.ps1', 'git-service.ps1')}
            names = {name for name in archive.namelist()
                     if any(name.startswith(f'skills/{skill}/') for skill in SKILLS)
                     and not name.endswith('/')}
            expected = EXPECTED | sync_modules.keys()
            assert names == expected, f'Unexpected or missing packaged skill files: {sorted(names ^ expected)}'
            for name, source in sync_modules.items():
                assert archive.read(name) == source.read_bytes(), name
            for path in paths:
                name = path.relative_to(ROOT).as_posix()
                assert name in names, f'Missing from archive: {name}'
                assert archive.read(name) == path.read_bytes(), f'Archive differs: {name}'
    print(f'Audited {len(paths)} files across {len(SKILLS)} skills' +
          (' and release ZIP' if args.archive else ''))


if __name__ == '__main__':
    main()
