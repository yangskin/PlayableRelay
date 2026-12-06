"""Install or serve Blender Lab MCP on Windows. Use a dedicated Blender profile."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT = Path(os.environ['LOCALAPPDATA'])/'PlayableRelay/modeling'
VERSION = '5.3.0'
ARCHIVE = 'blender-'+VERSION+'-windows-x64.zip'
SHA = '3ac567a63d59d9934f7b9213bfb27ba05760e1fb366f8f55c381573ec3eabfa8'
REV = 'dbbf836ad4b1025f14a2b3b504c43903f39e0b04'
SOURCE = ROOT/('blender_mcp-'+REV[:12])
PYTHON = ROOT/'server/Scripts/python.exe'
LAUNCHER = ROOT/'blender_mcp.py'
PROFILE = ROOT/'profile'
SERVER = 'blender-lab'
BLENDER = ROOT/Path(ARCHIVE).stem/'blender.exe'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def configure():
    os.environ.pop('TOKENHUB_API_KEY',None)
    for key in list(os.environ):
        if key.startswith('BLENDER_USER_'):
            os.environ.pop(key)
    os.environ['BLENDER_USER_RESOURCES'] = str(PROFILE)
    os.environ['BLENDER_PATH'] = str(BLENDER)


def install():
    ROOT.mkdir(exist_ok=True,parents=True)
    if not BLENDER.exists():
        archive = ROOT/ARCHIVE
        if not archive.exists():
            with tempfile.TemporaryDirectory(dir=ROOT) as temp:
                path = Path(temp)/ARCHIVE
                urllib.request.urlretrieve('https://download.blender.org/release/Blender5.3/'+ARCHIVE,path)
                if digest(path) != SHA:
                    raise ValueError('Blender download checksum mismatch.')
                path.rename(archive)
        if digest(archive) != SHA:
            raise ValueError('Blender archive checksum mismatch.')
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(ROOT)
    version = subprocess.check_output([BLENDER,'--version'],text=True).splitlines()[0]
    if version != 'Blender '+VERSION:
        raise ValueError('Unexpected Blender installation: '+version)
    if not SOURCE.exists():
        subprocess.run(['git','clone','--no-checkout','https://projects.blender.org/lab/blender_mcp.git',SOURCE],check=True)
        subprocess.run(['git','-C',SOURCE,'checkout','--detach',REV],check=True)
    if subprocess.check_output(['git','-C',SOURCE,'rev-parse','HEAD'],text=True).strip()!=REV:
        raise ValueError('Unexpected Blender Lab revision.')
    subprocess.run(['git','-C',SOURCE,'diff','--exit-code','HEAD','--','mcp','addon'],check=True)
    uv = shutil.which('uv') or str(ROOT.parent/'runtimes/uv-0.13.10/uv.exe')
    if not PYTHON.exists():
        subprocess.run([uv,'venv',PYTHON.parents[1],'--python',sys.executable],check=True)
    if not (ROOT/'server/Scripts/blender-mcp.exe').exists():
        subprocess.run([uv,'pip','install','--python',PYTHON,SOURCE/'mcp','mcp[cli]==1.29.0','pywin32'],check=True)
    subprocess.run([PYTHON,'-I','-c','import blmcp,win32job'],check=True)
    PROFILE.mkdir(exist_ok=True)
    check = [BLENDER,'--background','--disable-autoexec','--python-exit-code','1','--python-expr',
             "import bpy; assert 'bl_ext.user_default.mcp' in bpy.context.preferences.addons"]
    if not (PROFILE/'extensions/user_default/mcp/blender_manifest.toml').exists():
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            subprocess.run([BLENDER,'--background','--command','extension','build',
                            '--source-dir='+str(SOURCE/'addon/blender_mcp_addon'),'--output-dir='+folder],check=True)
            package, = Path(folder).glob('mcp-*.zip')
            subprocess.run([BLENDER,'--background','--online-mode','--factory-startup','--command',
                            'extension','install-file',package,'--repo','user_default','--enable'],check=True)
    subprocess.run(check,check=True)
    if LAUNCHER.resolve() != Path(__file__).resolve():
        shutil.copyfile(__file__,LAUNCHER)
    print(json.dumps({'blender':str(BLENDER),'revision':REV,'profile':str(PROFILE),'mcpServers':{SERVER:entry()}}))


def entry():
    return dict(command=str(PYTHON),args=['-I',str(LAUNCHER),'serve'],disabled=False)


def workbuddy():
    config = Path.home()/'.workbuddy/mcp.json'
    if not config.parent.is_dir() or not LAUNCHER.is_file() or not PYTHON.is_file():
        raise ValueError('Initialize WorkBuddy and install Blender Lab first.')
    before = config.read_bytes() if config.exists() else b'{}'
    settings = json.loads(before.decode('utf-8-sig'))
    servers = settings.setdefault('mcpServers',{})
    if SERVER in servers and servers[SERVER]!=entry():
        raise ValueError('Existing blender-lab settings differ. Preserve them and reconcile manually.')
    if SERVER not in servers:
        servers[SERVER] = entry()
        with tempfile.NamedTemporaryFile('w',dir=config.parent,delete=False,encoding='utf-8') as tmp:
            json.dump(settings,tmp,indent=2,ensure_ascii=False)
        if config.exists() and config.read_bytes()!=before:
            raise ValueError('WorkBuddy configuration changed during setup.')
        os.replace(tmp.name,config)
    print('WorkBuddy blender-lab configured. Reload connectors and verify tool discovery.')


def serve():
    import win32api
    import win32job
    import blmcp
    # Tie this disposable background session to the stdio process even on forced client exit.
    job = win32job.CreateJobObject(None,'')
    kind = win32job.JobObjectExtendedLimitInformation
    limits = win32job.QueryInformationJobObject(job,kind)
    limits['BasicLimitInformation']['LimitFlags'] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job,kind,limits)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    os.environ.update(BLENDER_MCP_HOST='127.0.0.1',BLENDER_MCP_PORT=str(port))
    child = subprocess.Popen([BLENDER,'--background','--online-mode','--disable-autoexec',
          '--command','blender_mcp','--host','127.0.0.1','--port',str(port)],
          stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
          creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        handle = win32api.OpenProcess(0x0101,False,child.pid)
        try:
            win32job.AssignProcessToJobObject(job,handle)
        finally:
            handle.Close()
        for _ in range(120):
            if child.poll() is not None:
                raise RuntimeError('Blender Lab extension stopped during startup.')
            with socket.socket() as probe:
                probe.settimeout(.1)
                if probe.connect_ex(('127.0.0.1',port))==0:
                    break
            time.sleep(.1)
        else:
            raise TimeoutError('Blender addon startup timed out.')
        sys.argv = ['blender-mcp','--transport','stdio']
        blmcp.main()
    finally:
        child.terminate()
        child.wait(timeout=10)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['install','workbuddy','serve'])
    configure()
    globals()[parser.parse_args().action]()
