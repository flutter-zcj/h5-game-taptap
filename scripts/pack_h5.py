#!/usr/bin/env python3
"""Pack an audited static build twice and compare the extracted runtime files."""
from argparse import ArgumentParser
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path, PurePosixPath
import re
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

# Conservative defaults for this workflow, not TapTap policy.
RUNTIME = set('html js mjs css png jpg jpeg webp gif avif ico wav mp3 ogg m4a aac woff woff2'.split())


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Entry(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'base':
            require(attrs.get('href', './') in ('.', './'), 'Unexpected <base> in index.html')
        for attr in ('src', 'poster', 'href'):
            if attr == 'href' and tag != 'link':
                continue
            if attr not in attrs:
                continue
            value = (attrs[attr] or '').strip()
            if value.startswith(('data:', 'blob:', '#')):
                continue
            url = urlsplit(value)
            path = PurePosixPath(unquote(url.path))
            require(value and url.path and not url.scheme and not url.netloc and
                    not path.is_absolute() and '..' not in path.parts and chr(92) not in value,
                    f'Expected a relative runtime asset in index.html: {value}')
            self.files.add(str(path))


def inspect(root, reviewed):
    require(root.is_dir() and not root.is_symlink(), 'Select a dedicated static build directory')
    files = {}
    for item in sorted(root.rglob('*')):
        path = item.relative_to(root)
        name = path.as_posix()
        require(not item.is_symlink() and chr(92) not in name and ':' not in name and
                all(not p.startswith('.') and p.lower() not in {'src', 'node_modules', 'tests', 'receipts', '__macosx'}
                    for p in path.parts), f'Unexpected path: {name}')
        if item.is_dir():
            continue
        ext = item.suffix.lower().lstrip('.')
        require(item.is_file() and (ext in RUNTIME or (ext in {'json','wasm','atlas','bin','ttf','otf','svg'} and name in reviewed)),
                f'Unreviewed file: {name}')
        require(ext != 'html' or name == 'index.html', f'Unexpected extra page: {name}')
        require(item.stat().st_size > 0, f'Empty file: {name}')
        files[name] = item.read_bytes()
    require(len({n.casefold() for n in files}) == len(files), 'Case-insensitive name collision')
    require('index.html' in files, 'Missing index.html at build root')
    require(not (reviewed - files.keys()), 'Reviewed file not found')
    page = Entry()
    page.feed(files['index.html'].decode('utf-8-sig'))
    page.close()
    missing = sorted(page.files - files.keys())
    require(not missing, f'Missing entry assets: {missing}')
    return files


def package(root, out, folder, reviewed):
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', folder), 'Use a simple archive directory name')
    require(not out.exists() and not out.is_symlink(), 'Choose a new output path, existing output is preserved')
    require(root.resolve() not in (out.resolve(), *out.resolve().parents), 'Put output outside build directory')
    files = inspect(root, set(reviewed))
    hashes = {name: sha256(data).hexdigest() for name, data in files.items()}
    manifest = {'files': hashes, 'count': len(files), 'archives': []}
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp)
        for suffix, prefix in [('', ''), ('-TapTap', folder + '/')]:
            archive = stage / (folder + suffix + '.zip')
            with ZipFile(archive, 'x') as target:
                for name, data in files.items():
                    info = ZipInfo(prefix + name, date_time=(1980, 1, 1, 0, 0, 0))
                    info.external_attr = 0o100644 << 16
                    target.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=7)
            with ZipFile(archive) as target:
                require(target.testzip() is None, 'ZIP integrity error')
                require(target.namelist() == [prefix + name for name in files], 'Unexpected ZIP layout')
                target.extractall(stage / 'extract' / archive.stem)
            entry = Path('extract') / archive.stem / prefix
            extracted = stage / entry
            verify = {f.relative_to(extracted).as_posix(): sha256(f.read_bytes()).hexdigest()
                      for f in extracted.rglob('*') if f.is_file()}
            require(verify == hashes, 'Extracted runtime differs from build')
            manifest['archives'].append({'file': archive.name, 'bytes': archive.stat().st_size,
                                         'sha256': sha256(archive.read_bytes()).hexdigest(),
                                         'entry': prefix + 'index.html', 'serve_dir': entry.as_posix()})
        (stage / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + chr(10), encoding='utf-8')
        out.mkdir()
        for item in list(stage.iterdir()):
            item.rename(out / item.name)
    return {'output': str(out.resolve()), 'files': len(files), 'archives': manifest['archives']}


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('build', type=Path)
    cli.add_argument('new_output', type=Path)
    cli.add_argument('--folder', required=True, help='ASCII wrapper name for the platform archive')
    cli.add_argument('--reviewed-file', action='append', default=[], help='Exact audited runtime path, e.g. assets/atlas.json')
    args = cli.parse_args()
    try:
        print(json.dumps(package(args.build, args.new_output, args.folder, args.reviewed_file), ensure_ascii=False, indent=2))
    except (ValueError, OSError) as error:
        cli.error(str(error))
