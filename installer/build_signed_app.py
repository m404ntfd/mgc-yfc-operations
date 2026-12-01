"""Build the existing one-file launchers with signed, verified nested binaries."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from installer.signing_bundle import require_signing, sign_files, verify_bundle
from installer.release_policy import unsigned_release

APPLICATIONS = {
    'remote': ('MGC YFC Operations Remote Manager', 'remote/remote_manager.py', 'remote', False),
    'server': ('MGC YFC Operations Server', 'server_desktop.py', 'dispatch', False),
    'console': ('MGC YFC Operations Server Console', 'server_desktop.py', 'dispatch', True),
    'desk': ('MGC YFC Point of Sale', 'pos_desktop.py', 'desk', False),
    'office': ('CoastYouth Retail OFFICE', 'office_desktop.py', 'office', False),
    'ops': ('CoastYouth Retail STORE OPS', 'store_ops_desktop.py', 'store-ops', False),
    'registration': ('CoastYouth Retail Computer Registration', 'computer_setup.py', 'remote', False),
}


def spec_source(key, *, signed=True):
    name, entry, icon, console = APPLICATIONS[key]
    datas = []
    if key in ('server', 'console', 'remote'):
        datas.append((str(ROOT / f'assets/{icon}.ico'), 'assets'))
    if key in ('server', 'console'):
        datas.append((str(ROOT / 'assets/dispatch.png'), 'assets'))
    hidden = ['pystray._win32'] if key in ('server', 'console') else []
    signing_steps = 'a.binaries = sign_toc(a.binaries)\na.datas = sign_toc(a.datas)' if signed else '# Explicit version-specific unsigned release; do not change vendor binaries.'
    return f'''import sys
sys.path.insert(0, {str(ROOT)!r})
from installer.signing_bundle import sign_toc
a = Analysis([{str(ROOT / entry)!r}], pathex=[{str(ROOT)!r}], binaries=[],
             datas={datas!r}, hiddenimports={hidden!r}, hookspath=[],
             runtime_hooks=[], excludes=[], noarchive=False)
{signing_steps}
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name={name!r},
          debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
          console={console!r}, icon=[{str(ROOT / f'assets/{icon}.ico')!r}])
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('application', choices=[*APPLICATIONS, 'verify-all'])
    args = parser.parse_args()
    signed = not unsigned_release()
    if args.application == 'verify-all':
        for name, *_ in APPLICATIONS.values():
            executable = ROOT / 'dist' / (name + '.exe')
            if signed:
                sign_files([executable], verify_only=True, first_party=True)
            verify_bundle(executable, signatures=signed)
        return
    if signed:
        require_signing()
    specs = ROOT / 'build' / 'signed-specs'
    specs.mkdir(parents=True, exist_ok=True)
    spec = specs / f'{args.application}.spec'
    spec.write_text(spec_source(args.application, signed=signed), encoding='utf-8')
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                    '--distpath', str(ROOT / 'dist'), '--workpath', str(ROOT / 'build/frozen'),
                    str(spec)], cwd=ROOT, check=True)
    executable = ROOT / 'dist' / (APPLICATIONS[args.application][0] + '.exe')
    if signed:
        sign_files([executable], first_party=True)
    verify_bundle(executable, signatures=signed)


if __name__ == '__main__':
    main()
