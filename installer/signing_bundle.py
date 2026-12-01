"""Sign native dependencies before one-file packaging; verify extracted payloads.

This module is build-only. It never reads or modifies installed application data.
Third-party files are copied into a per-build staging area before signing.
"""
import hashlib
import io
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PE_SUFFIXES = {'.exe', '.dll', '.pyd', '.ocx', '.sys'}


def is_pe(stream):
    if stream.read(2) != b'MZ':
        return False
    stream.seek(0x3c)
    offset = stream.read(4)
    if len(offset) != 4:
        return False
    stream.seek(struct.unpack('<I', offset)[0])
    return stream.read(4) == b'PE\0\0'


def require_signing():
    if os.name != 'nt':
        raise RuntimeError('Production signing builds require Windows.')
    for key in ('SIGNING_METADATA', 'SIGNING_PUBLISHER', 'SIGNING_SIGNTOOL', 'SIGNING_DLIB'):
        if not os.environ.get(key):
            raise RuntimeError(f'{key} is not configured. Refusing an unsigned release build.')


def sign_files(paths, *, verify_only=False, first_party=False):
    paths = sorted({str(Path(p).resolve()) for p in paths})
    if not paths:
        raise RuntimeError('No native files found to verify.')
    directory = ROOT / 'build' / 'signature-manifests'
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', suffix='.json',
                                     dir=directory, delete=False) as handle:
        json.dump(paths, handle)
        manifest = Path(handle.name)
    command = ['pwsh', '-NoProfile', '-NonInteractive', '-File',
               str(ROOT / 'installer/signing/sign-files.ps1'), '-FileList', str(manifest)]
    if verify_only:
        command.append('-VerifyOnly')
    if first_party:
        command.append('-FirstParty')
    try:
        subprocess.run(command, check=True)
    finally:
        manifest.unlink(missing_ok=True)


def sign_toc(entries, *, signer=sign_files, staging=None):
    """Return replacement TOC paths without touching Python or dependency installs."""
    staging = Path(staging or ROOT / 'build' / 'signed-dependencies')
    result, paths = [], []
    for destination, source, kind in entries:
        if kind == 'SYMLINK':
            raise RuntimeError(f'Unexpected Windows bundle symlink: {destination}')
        path = Path(source)
        with path.open('rb') as stream:
            native = is_pe(stream)
        if path.suffix.lower() in PE_SUFFIXES and not native:
            raise RuntimeError(f'Invalid native payload: {path.name}')
        if native:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            copied = staging / digest / path.name
            if not copied.exists():
                copied.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, copied)
            paths.append(copied)
            source = str(copied)
        result.append((destination, source, kind))
    if paths:
        signer(paths)
    return result


def extract_native_payloads(reader, directory):
    """Inspect every data/binary entry, including DLLs mistakenly marked as data."""
    directory = Path(directory).resolve()
    paths = []
    for name, entry in reader.toc.items():
        if entry[-1] not in ('b', 'x'):
            continue
        relative = PureWindowsPath(name)
        if relative.is_absolute() or relative.drive or '..' in relative.parts or ':' in name:
            raise RuntimeError(f'Unsafe archive entry: {name}')
        contents = reader.extract(name)
        native = is_pe(io.BytesIO(contents))
        if relative.suffix.lower() in PE_SUFFIXES and not native:
            raise RuntimeError(f'Invalid native archive payload: {name}')
        if native:
            target = directory.joinpath(*relative.parts)
            if not target.resolve().is_relative_to(directory):
                raise RuntimeError(f'Unsafe archive entry: {name}')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(contents)
            paths.append(target)
    if not paths:
        raise RuntimeError('Frozen executable contained no native dependencies.')
    return paths


def verify_bundle(executable, *, signatures=True):
    from PyInstaller.archive.readers import CArchiveReader
    parent = ROOT / 'build' / 'signature-verification'
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as directory:
        paths = extract_native_payloads(CArchiveReader(str(executable)), directory)
        if signatures:
            sign_files(paths, verify_only=True)
