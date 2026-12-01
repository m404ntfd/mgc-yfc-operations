"""An explicit, version-limited unsigned release; future versions require signing."""
import argparse
import json
import os
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def unsigned_release(root=ROOT):
    version = (root / 'VERSION').read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+', version):
        raise ValueError('Invalid release version.')
    policy = root / 'installer/release_policy.json'
    if not policy.exists():
        return False
    value = json.loads(policy.read_text(encoding='utf-8'))
    if not isinstance(value, dict) or not re.fullmatch(r'\d+\.\d+\.\d+', str(value.get('unsigned_version', ''))):
        raise ValueError('Invalid version-specific release authorization.')
    if not value.get('reason') or not value.get('authorized_on'):
        raise ValueError('Unsigned release authorization is incomplete.')
    return value['unsigned_version'] == version


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--github-output', action='store_true')
    args = parser.parse_args()
    unsigned = unsigned_release()
    if args.github_output:
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write('signed=' + str(not unsigned).lower() + '\n')
    print('unsigned' if unsigned else 'signed')
