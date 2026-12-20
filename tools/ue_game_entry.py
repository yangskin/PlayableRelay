"""Read-only game entry checks. Project defaults are hints, the actual PIE world is authoritative."""
from pathlib import Path
import re

SECTION = '/script/enginesettings.gamemapssettings'
KEYS = {'gamedefaultmap':'map', 'editorstartupmap':'editorMap', 'globaldefaultgamemode':'gameMode'}


def settings(path):
    if not path.is_file():
        return {}
    data = path.read_bytes()
    text = data.decode('utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig', errors='replace')
    active = False
    found = {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('['):
            active = line.partition(']')[0][1:].strip().lower() == SECTION
        if active:
            key, _, value = line.partition('=')
            name = KEYS.get(key.strip().lower())
            if name:
                value = value.partition(';')[0].strip().strip('"')
                if "'" in value:
                    value = value.split("'", 2)[1]
                found[name] = '' if value.lower()=='none' else value
    return found


def package(value):
    """Never repair host paths or translate arbitrary file names to UE packages."""
    if not isinstance(value, str) or not re.fullmatch(r'/\w+(?:/\w+)+(?:\.\w+)?', value):
        return None
    name, _, obj = value.partition('.')
    if obj and name.rsplit('/',1)[1] != obj:
        return None
    return name


def plan(project, requested=None):
    config = project.parent/'Config'
    defaults = settings(config/'DefaultEngine.ini')
    ignored = settings(config/'DefaultGame.ini')
    issues = []
    for field, value in ignored.items():
        if value and defaults.get(field) != value:
            issues.append(dict(code='wrong_config_file', field=field, value=value,
                               file='Config/DefaultGame.ini', expected='Config/DefaultEngine.ini'))
    value = defaults.get('map') if requested is None else requested
    level = package(value)
    exists = None
    if requested is not None or value:
        if not level:
            issues.append(dict(code='invalid_map_package', value=str(value)[:240]))
        elif level.startswith('/Game/'):
            exists = (project.parent/'Content'/(level[6:]+'.umap')).is_file()
            if not exists:
                issues.append(dict(code='map_not_found', value=level))
    mode = defaults.get('gameMode','')
    if mode.startswith('/Game/'):
        path = package(mode.removesuffix('_C'))
        if not path or not (project.parent/'Content'/(path[6:]+'.uasset')).is_file():
            issues.append(dict(code='game_mode_asset_missing', value=mode))
    return dict(map=level, mapExists=exists, configured=defaults, issues=issues)


def startup_error(report):
    for item in report['issues']:
        if item['code'] in ('map_not_found','invalid_map_package'):
            return item['code']
    return None


def evaluate(project, pid, level, sample, expected=None):
    """Check the active runtime, including possession, independently of game-specific rules."""
    entry = plan(project, level)
    actual = {k:sample.get(k) for k in ('world','gameMode','controller','pawn','local','begun','possessed','seconds')}
    actual['map'] = re.sub(r'(?<=/)UEDPIE_\d+_', '', sample.get('package',''), count=1)
    issues = [item['code'] for item in entry['issues']]
    def check(ok, reason):
        if not ok:
            issues.append(reason)
    check(sample.get('pid')==pid and Path(sample.get('project','')).resolve()==project, 'identity_changed')
    check(actual['map']==level and actual['world'], 'wrong_pie_world')
    check(actual['begun'] is True, 'play_not_begun')
    check(actual['controller'] and actual['local'] is True, 'no_local_controller')
    check(actual['possessed'] is True and actual['pawn'], 'no_possessed_pawn')
    mode = expected or entry['configured'].get('gameMode')
    if mode:
        check(actual['gameMode']==mode, 'wrong_game_mode')
    elif not actual['gameMode'] or actual['gameMode'] in ('/Script/Engine.GameModeBase','/Script/Engine.GameMode'):
        issues.append('unconfirmed_default_mode')
    return dict(ready=not issues, issues=list(dict.fromkeys(issues)), expectedMode=mode, actual=actual)
