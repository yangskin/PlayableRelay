"""Verify operations-bundle assembly with a controlled temporary init archive.

This is a packaging unit test; it does not build or validate a release runtime.
"""
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import tomllib
from unittest.mock import patch
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
import package_remote_skill

with (root / 'pyproject.toml').open('rb') as file:
    version = tomllib.load(file)['project']['version']

with tempfile.TemporaryDirectory(prefix='relay-workbuddy-package-') as directory:
    temporary = Path(directory)
    init = temporary / f'playablerelay-init-{version}.zip'
    with ZipFile(init, 'w') as bundle:
        bundle.writestr('playablerelay-init/SKILL.md', 'controlled packaging fixture\n')
    before = sha256(init.read_bytes()).hexdigest()
    init.with_suffix('.zip.sha256').write_text(f'{before}  {init.name}\n', encoding='ascii')
    with patch.object(package_remote_skill, 'build', return_value=temporary / 'unused.zip'), \
         patch.object(package_remote_skill, 'build_init_skill', return_value=init):
        archive = package_remote_skill.build_remote_skill(temporary)
        field_archive = package_remote_skill.build_remote_skill(temporary, field_revision=1)
    assert field_archive.name == f'playablerelay-remote-deploy-{version}-field.1.zip'
    assert field_archive.read_bytes() == archive.read_bytes()
    assert field_archive.with_suffix('.zip.sha256').read_text('ascii').split() == [
        sha256(field_archive.read_bytes()).hexdigest(), field_archive.name]
    assert archive.name == f'playablerelay-remote-deploy-{version}.zip'
    with ZipFile(archive) as bundle:
        names = set(bundle.namelist())
        assert bundle.read('playablerelay-remote-deploy/LICENSE') == (root / 'LICENSE').read_bytes()
        for name in ('scripts/Expand-RelayVerifiedInitSkill.ps1',
                     'scripts/Install-RelayWorkBuddyProjectSkill.ps1',
                     'scripts/Invoke-RelayRemoteDeployment.ps1',
                     'scripts/Get-RelayClientQuotaStatus.ps1',
                     'scripts/Watch-RelayGitService.ps1',
                     'scripts/Test-RelayOfflineProject.ps1',
                     'scripts/offline-sandbox/verify.py', 'scripts/offline-sandbox/probe.py',
                     'scripts/offline-sandbox/launcher.cpp'):
            assert 'playablerelay-remote-deploy/' + name in names, name
        embedded = bundle.read('playablerelay-remote-deploy/assets/' + init.name)
        assert sha256(embedded).hexdigest() == before
    assert sha256(init.read_bytes()).hexdigest() == before
    init.with_suffix('.zip.sha256').write_text('0' * 64 + '\n', encoding='ascii')
    with patch.object(package_remote_skill, 'build', return_value=temporary / 'unused.zip'), \
         patch.object(package_remote_skill, 'build_init_skill', return_value=init):
        try:
            package_remote_skill.build_remote_skill(temporary)
        except ValueError as error:
            assert 'differs from its published digest' in str(error)
        else:
            raise AssertionError('Mismatched init digest was accepted')

print('WORKBUDDY_OPERATIONS_BUNDLE_OK controlled_fixture, version, digest')
