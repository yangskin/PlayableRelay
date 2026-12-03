"""Exercise additive install and conflict recovery using synthetic asset bytes."""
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
