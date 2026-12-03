"""Exercise additive install and conflict recovery using synthetic asset bytes."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import ue_platforming_template as template


with TemporaryDirectory() as folder:
    root = Path(folder)
    project = root / 'game/Game.uproject'
    project.parent.mkdir()
    project.write_text('{}')
    version = root / 'Engine/Build/Build.version'
    version.parent.mkdir(parents=True)
    version.write_text(json.dumps(dict(MajorVersion=5, MinorVersion=9, Changelist=101)))
    templates = root / 'Templates'
    (templates / 'TP_ThirdPersonBP/Content').mkdir(parents=True)
    for level, name in template.PACKS:
        pack = templates / 'TemplateResources' / level / name
        subdirs = ['Content'] if name != 'Variant_Platforming' else ['Content', '__ExternalActors__', '__ExternalObjects__']
        for subdir in subdirs:
            (pack / subdir).mkdir(parents=True)
        (pack / 'FeaturePack').mkdir()
        (pack / 'FeaturePack/manifest.json').write_text(json.dumps({'Ident': name + level, 'AdditionalFiles': {
            'DestinationFilesFolder': name, 'AdditionalFilesList': [
                f'Templates/TemplateResources/{level}/{name}/{subdir}/*.*' for subdir in subdirs]}}))
    variant = templates / 'TemplateResources/Standard/Variant_Platforming/Content'
    for key, suffix in ((template.MAP, '.umap'), (template.PAWN, '.uasset'), (template.MODE, '.uasset')):
        asset = variant / (key.split('/', 1)[1] + suffix)
        asset.parent.mkdir(parents=True, exist_ok=True)
        asset.write_bytes(bytes.fromhex('c1832a9e') + b'fixture')
    try:
        template.sources(root)
    except FileNotFoundError as error:
        assert 'Characters' in str(error)
    else:
        raise AssertionError('Accepted empty shared packs.')
    originals = {}
    for index, name in enumerate(('Characters/Hero.uasset', 'Variant_Platforming/Platform.umap')):
        source = root / str(index)
        source.write_bytes(b'original-' + bytes([index]))
        originals[Path(name)] = source
    content = project.parent / 'Content'
    level, hero = content / 'Variant_Platforming/Platform.umap', content / 'Characters/Hero.uasset'
    level.parent.mkdir(parents=True)
    level.write_bytes(b'edited')
    with patch.object(template, 'sources', return_value=(originals, 101)):
        try:
            template.install(project, root)
        except template.TemplateError as exc:
            assert exc.code == 'template_asset_conflict' and str(exc) == 'Variant_Platforming/Platform.umap'
        else:
            raise AssertionError('Expected an existing asset conflict.')
        assert level.read_bytes() == b'edited' and not hero.exists()
        level.unlink()
        first = template.install(project, root)
        assert (first['status'], first['added'], first['reused']) == ('installed', 2, 0)
        # An interrupted install may already have published a subset of complete packages.
        hero.unlink()
        resumed = template.install(project, root)
        assert (resumed['status'], resumed['added'], resumed['reused']) == ('installed', 1, 1)
        assert template.install(project, root)['status'] == 'reused'
        assert hero.read_bytes() == originals[Path('Characters/Hero.uasset')].read_bytes()

print('Template install, preflight conflict, resume and idempotence passed.')
