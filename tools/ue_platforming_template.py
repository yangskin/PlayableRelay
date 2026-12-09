"""Backend for the project-bound install_platforming_template_assets MCP action."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import stat
from tempfile import NamedTemporaryFile


MAP = 'Variant_Platforming/Lvl_Platforming'
PAWN = 'Variant_Platforming/Blueprints/BP_PlatformingCharacter'
MODE = 'Variant_Platforming/Blueprints/BP_PlatformingGameMode'
PACKS = (('High', 'Characters'), ('High', 'Input'), ('High', 'LevelPrototyping'),
         ('Standard', 'Variant_Platforming'))


class TemplateError(Exception):
    def __init__(self, code, detail, recovery):
        super().__init__(detail)
        self.code = code
        self.recovery = recovery


def checked(path):
    if path.is_symlink() or (os.path.lexists(path) and
            getattr(path.lstat(), 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise TemplateError('template_link_conflict', str(path),
                            'Use a regular project Content folder and installed template files.')
    return path


def collect(source, mount, packages):
    checked(source)
    if not source.is_dir():
        raise FileNotFoundError(source)
    def walk_error(error):
        raise error
    for folder, dirs, files in os.walk(source, onerror=walk_error):
        folder = Path(folder)
        for name in dirs:
            checked(folder / name)
        for name in files:
            item = checked(folder / name)
            if item.suffix.lower() in ('.uasset', '.umap', '.ubulk', '.uexp'):
                dest = mount / item.relative_to(source)
                if dest in packages:
                    raise ValueError('Duplicate template destination: ' + str(dest))
                packages[dest] = item


def sources(engine, template=None):
    version = json.loads((engine / 'Engine/Build/Build.version').read_text('utf-8-sig'))
    if (version['MajorVersion'], version['MinorVersion']) != (5, 9):
        raise ValueError('Expected the UE 5.9 templates.')
    templates = engine / 'Templates'
    packages = {}
    if template is not None and not re.fullmatch(r'TP_[A-Za-z0-9_]+BP', template):
        raise ValueError('Expected the directory name of an installed Blueprint template.')
    selected = checked(templates / (template or 'TP_ThirdPersonBP'))
    collect(selected / 'Content', Path(), packages)
    packs = PACKS
    if template:
        definitions = (selected / 'Config/TemplateDefs.ini').read_text('utf-8-sig')
        packs = []
        for line in definitions.splitlines():
            if line.strip().startswith('SharedContentPacks='):
                match = re.fullmatch(r'SharedContentPacks=\(MountName="(\w+)",DetailLevels=\("([A-Za-z]+)"\)\)', line.strip())
                if not match:
                    raise ValueError('Unrecognized shared content pack declaration: ' + line)
                packs.append((match[2], match[1]))
    for level, name in packs:
        pack = templates / 'TemplateResources' / level / name
        manifest = json.loads((pack / 'FeaturePack/manifest.json').read_text('utf-8-sig'))
        extra = manifest['AdditionalFiles']
        if manifest['Ident'] != name + level or extra['DestinationFilesFolder'] != name:
            raise ValueError('Unexpected installed feature pack: ' + name)
        subdirs = [Path(pattern).parent.name for pattern in extra['AdditionalFilesList']]
        if 'Content' not in subdirs or set(subdirs) - {'Content', '__ExternalActors__', '__ExternalObjects__'}:
            raise ValueError('Unexpected shared content directory: ' + name)
        expected = sorted(f'Templates/TemplateResources/{level}/{name}/{d}/*.*' for d in subdirs)
        if sorted(extra['AdditionalFilesList']) != expected:
            raise ValueError('Unexpected feature pack layout: ' + name)
        for directory in subdirs:
            mount = Path(name) if directory == 'Content' else Path(directory, name)
            collect(pack / directory, mount, packages)
    if template:
        if not packages:
            raise ValueError('Installed template contains no asset packages.')
        return packages, version['Changelist']
    for key in (MAP + '.umap', PAWN + '.uasset', MODE + '.uasset',
                'Characters/Mannequins/Meshes/SKM_Manny_Simple.uasset',
                'Input/Actions/IA_Jump.uasset', 'Input/IMC_Default.uasset',
                'LevelPrototyping/Meshes/SM_Cube.uasset'):
        if Path(key) not in packages:
            raise FileNotFoundError(key)
        with packages[Path(key)].open('rb') as source:
            if source.read(4) != bytes.fromhex('c1832a9e'):
                raise ValueError('Incomplete UE package: ' + key)
    for directory in ('__ExternalActors__', '__ExternalObjects__'):
        if not any(path.parts[0] == directory and path.suffix == '.uasset' for path in packages):
            raise ValueError('Missing world partition packages in ' + directory)
    return packages, version['Changelist']


def digest(path):
    hasher = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            hasher.update(block)
    return hasher.hexdigest()


def destination(content, relative):
    path = checked(content)
    for part in relative.parts:
        path = checked(path / part)
    return path


def install(project, engine, template=None):
    if project.suffix.lower() != '.uproject' or not project.is_file():
        raise ValueError('Expected the bound .uproject descriptor.')
    packages, changelist = sources(engine, template)
    content = project.parent / 'Content'
    pending = []
    for relative, source in packages.items():
        target = destination(content, relative)
        if not target.exists():
            pending.append(relative)
        elif not target.is_file() or source.stat().st_size != target.stat().st_size or digest(source) != digest(target):
            raise TemplateError('template_asset_conflict', relative.as_posix(),
                                'Inspect the existing project asset. Use a separate project to obtain a pristine baseline.')
    # Publish package bytes before maps so the running editor can discover complete files.
    for relative in sorted(pending, key=lambda key: (key.suffix == '.umap', key)):
        target = destination(content, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
        try:
            shutil.copyfile(packages[relative], temporary)
            if os.name == 'nt':
                os.rename(temporary, target)  # Windows rejects an existing destination.
            else:
                os.link(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    receipt = {'status': 'installed' if pending else 'reused', 'template': template or 'TP_ThirdPersonBP',
               'changelist': changelist, 'added': len(pending), 'reused': len(packages) - len(pending)}
    if template:
        receipt['maps'] = sorted('/Game/' + key.with_suffix('').as_posix() for key in packages if key.suffix == '.umap')
    else:
        receipt.update(variant='Platforming', map='/Game/' + MAP, pawn='/Game/' + PAWN + '.BP_PlatformingCharacter_C',
                       gameMode='/Game/' + MODE + '.BP_PlatformingGameMode_C')
    return receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--engine', type=Path, required=True)
    parser.add_argument('--template')
    args = parser.parse_args()
    try:
        result = install(args.project.resolve(), args.engine.resolve(), args.template)
    except TemplateError as exc:
        result = dict(status='failed', error=exc.code, message=str(exc), recovery=exc.recovery)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        result = dict(status='failed', error='template_source_unavailable', message=str(exc),
                      recovery='Check the UE 5.9 Templates and Feature Packs installation, then retry.')
    except OSError as exc:
        result = dict(status='failed', error='template_io_error', message=str(exc),
                      recovery='Check available space and file access. Retry to reuse completed packages.')
    print(json.dumps(result))
    return int(result['status'] == 'failed')


if __name__ == '__main__':
    raise SystemExit(main())
