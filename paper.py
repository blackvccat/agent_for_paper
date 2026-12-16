#!/usr/bin/env python3
"""Portable, explicit bootstrap. No installation or network on ordinary calls."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
INDEX = '入口核验.json'
SKILL = 'paper-figure-workflow'
USAGE = """python3 paper.py setup [--wheelhouse DIR]    create a private Python environment
python3 paper.py install-skill SKILLS_DIR   copy a verified portable skill to a new folder
python3 paper.py verify                     verify the bundle without Python dependencies
python3 paper.py guard --plan FILE ...      run the shared workflow guard
python3 paper.py design --source PDF --out NEW   metered model trial (sends evidence to Codex)
python3 paper.py doctor --summary           inspect runtime and backends
python3 paper.py --help                    list harness commands
All other arguments go to harness/cli.py. Relative paths refer to the calling directory.
"""


def index(root):
    data = json.loads((root / INDEX).read_text(encoding='utf-8'))
    files = data['files']
    if not {'paper.py', 'module.json', SKILL+'/SKILL.md', 'harness/cli.py',
            'requirements.txt', SKILL+'/scripts/workflow_guard.py'} <= files.keys():
        raise ValueError('Incomplete distribution index')
    for name, expected in files.items():
        rel = PurePosixPath(name)
        path = root / name
        if (not rel.parts or rel.is_absolute() or '..' in rel.parts or name != str(rel)
                or ':' in name or '\\' in name or rel.parts[0] in ('runs', '.workflow', '.git')
                or not path.is_file() or path.resolve() != path
                or hashlib.sha256(path.read_bytes()).hexdigest() != expected):
            raise ValueError('Missing, linked or modified distribution file: '+name)
    if data['version'] != json.loads((root/'module.json').read_text(encoding='utf-8'))['version']:
        raise ValueError('Stale distribution version')
    return data


def env_dir(data):
    base = Path(os.environ.get('PAPER_FIGURE_HOME', Path.home()/'.local/share/agent-for-paper'))
    if not base.is_absolute():
        raise ValueError('PAPER_FIGURE_HOME must be an absolute path')
    pin = data['files']['requirements.txt']
    if len(pin) != 64 or any(c not in '0123456789abcdef' for c in pin):
        raise ValueError('Invalid environment digest')
    return base / ('env-' + pin[:16])


def python_at(folder):
    return folder / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def setup(data, args):
    if args and (len(args) != 2 or args[0] != '--wheelhouse' or not Path(args[1]).is_dir()):
        raise ValueError(USAGE)
    folder = env_dir(data)
    exe = python_at(folder)
    complete = folder / '.paper-ready'
    if folder.exists():
        if not complete.is_file() or not exe.is_file():
            raise ValueError(f'Incomplete environment at {folder}. Choose a new PAPER_FIGURE_HOME or inspect before removing.')
    else:
        print('Creating Python environment at', folder, flush=True)
        subprocess.run([sys.executable, '-m', 'venv', str(folder)], check=True)
        flags = ['--no-index', '--find-links', args[1]] if args else []
        subprocess.run([str(exe), '-m', 'pip', 'install', '--disable-pip-version-check',
                        *flags, '-r', str(ROOT/'requirements.txt')], check=True)
    subprocess.run([str(exe), '-m', 'pip', 'check'], check=True)
    subprocess.run([str(exe), '-B', str(ROOT/'harness/cli.py'), 'doctor', '--summary'], check=True)
    complete.touch()
    print('Ready:', exe)


def install(root, data, parent):
    parent = parent.expanduser().resolve()
    dest = parent / SKILL
    if dest.exists() or dest.is_symlink():
        raise ValueError('Refusing to replace an installed skill. Move it outside the skills directory first: '+str(dest))
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent, prefix='.paper-') as tmp:
        stage = Path(tmp).resolve() / SKILL
        runtime = stage / '.runtime'
        for name in [INDEX, *data['files']]:
            target = runtime / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root/name, target)
        if index(runtime) != data:
            raise ValueError('Bundle changed during copy')
        meta = (runtime/SKILL/'SKILL.md').read_text(encoding='utf-8').split('---', 2)[1]
        (stage/'SKILL.md').write_text('---'+meta+'---\n\n'
            'Use the bundled [workflow](.runtime/paper-figure-workflow/SKILL.md) in full. '
            'Resolve .runtime relative to this skill file. Run python3 "<skill-directory>/.runtime/paper.py" doctor --summary. '
            'Keep all outputs in the user workspace. Never approve a draft without independent reviews.\n',
            encoding='utf-8')
        shutil.copytree(runtime/SKILL/'agents', stage/'agents')
        stage.rename(dest)
    print(dest/'SKILL.md')


def main(args):
    if not args or args == ['help']:
        print(USAGE)
        return 0
    if args[0] in ('setup', 'verify', 'install-skill'):
        data = index(ROOT)
        if args[0] == 'setup':
            setup(data, args[1:])
        elif args == ['verify']:
            print(json.dumps(dict(version=data['version'], verified=len(data['files']), approved=False)))
        elif len(args) == 2 and args[0] == 'install-skill':
            install(ROOT, data, Path(args[1]))
        else:
            raise ValueError(USAGE)
        return 0
    # Per-call verification remains in doctor. Stage-specific commands should not
    # rehash fonts or read a model transcript just to locate the interpreter.
    data = json.loads((ROOT/INDEX).read_text(encoding='utf-8'))
    folder = env_dir(data)
    configured = os.environ.get('PAPER_FIGURE_PYTHON')
    if configured and not Path(configured).is_absolute():
        raise ValueError('PAPER_FIGURE_PYTHON must be an absolute path')
    exe = configured or (str(python_at(folder)) if (folder/'.paper-ready').exists() else sys.executable)
    script = 'harness/cli.py'
    if args[0] == 'guard':
        script = SKILL+'/scripts/workflow_guard.py'
        args = args[1:]
    env = os.environ.copy()
    env.setdefault('PAPER_FIGURE_MATH_CACHE', str(folder.parent/'math'/folder.name))
    return subprocess.call([exe, '-B', str(ROOT/script), *args], env=env)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, KeyError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
        print('paper.py:', exc, file=sys.stderr)
        sys.exit(2)
