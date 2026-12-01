"""Safety checks for signing, without a cloud account or real signing charges."""
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from installer import signing_bundle as signing
from installer.build_signed_app import APPLICATIONS, spec_source
from installer.release_policy import unsigned_release


def pe_bytes(tail=b'fixture'):
    data = bytearray(128)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 0x3c, 64)
    data[64:68] = b'PE\0\0'
    return bytes(data) + tail


class FakeArchive:
    def __init__(self, items):
        self.items = items
        self.toc = {name: (0, len(data), len(data), 1, kind)
                    for name, (kind, data) in items.items()}

    def extract(self, name):
        return self.items[name][1]


class SigningTests(unittest.TestCase):
    def test_unsigned_authorization_applies_only_to_its_exact_version(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'installer').mkdir();(root/'VERSION').write_text('0.68.0')
            self.assertFalse(unsigned_release(root))
            policy=root/'installer/release_policy.json'
            policy.write_text(json.dumps(dict(unsigned_version='0.68.0',authorized_on='2026-12-01',reason='Owner authorization')))
            self.assertTrue(unsigned_release(root))
            (root/'VERSION').write_text('0.69.0');self.assertFalse(unsigned_release(root))
            policy.write_text('{"unsigned_version":"*"}')
            with self.assertRaises(ValueError):unsigned_release(root)

    def test_explicit_unsigned_specs_keep_packaging_and_disable_binary_rewriting(self):
        for key in APPLICATIONS:
            source=spec_source(key,signed=False);compile(source,'<authorized unsigned spec>','exec')
            self.assertIn('strip=False, upx=False',source)
            self.assertNotIn('a.binaries = sign_toc',source)
            self.assertNotIn('a.datas = sign_toc',source)

    def test_stages_dependencies_without_changing_originals_and_preserves_destinations(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            original = base / 'vendor.dll'
            original.write_bytes(pe_bytes())
            data = base / 'logo.png'
            data.write_bytes(b'png fixture')
            signed = []

            def signer(paths):
                for path in paths:
                    self.assertNotEqual(path, original)
                    path.write_bytes(path.read_bytes() + b'signed-fixture')
                    signed.append(path)

            toc = [('package/vendor.dll', str(original), 'BINARY'),
                   ('assets/logo.png', str(data), 'DATA')]
            actual = signing.sign_toc(toc, signer=signer, staging=base/'stage')
            self.assertEqual(original.read_bytes(), pe_bytes())
            self.assertEqual(actual[0][0], 'package/vendor.dll')
            self.assertEqual(actual[0][2], 'BINARY')
            self.assertEqual(actual[1], toc[1])
            self.assertEqual(Path(actual[0][1]).read_bytes(), pe_bytes()+b'signed-fixture')
            self.assertEqual(len(signed), 1)

    def test_detects_native_data_without_executable_extension(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/'payload.dat'
            p.write_bytes(pe_bytes())
            calls = []
            signing.sign_toc([('payload.dat', str(p), 'DATA')],
                             signer=lambda paths: calls.extend(paths), staging=Path(folder)/'stage')
            self.assertEqual(len(calls), 1)

    def test_signature_failure_stops_packaging(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/'bad.dll'
            p.write_bytes(pe_bytes())
            def fail(paths):
                raise RuntimeError('signature rejected')
            with self.assertRaisesRegex(RuntimeError, 'signature rejected'):
                signing.sign_toc([('bad.dll', str(p), 'BINARY')], signer=fail,
                                 staging=Path(folder)/'stage')

    def test_malformed_native_payload_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/'broken.pyd'
            p.write_bytes(b'MZ not a real PE')
            with self.assertRaisesRegex(RuntimeError, 'Invalid native payload'):
                signing.sign_toc([('broken.pyd', str(p), 'EXTENSION')],
                                 signer=lambda _: self.fail('must not sign invalid input'))

    def test_extracted_binary_and_data_both_are_verified(self):
        archive = FakeArchive({'python.dll': ('b', pe_bytes()),
                               'webview/loader.dat': ('x', pe_bytes(b'loader')),
                               'photo.png': ('x', b'image'), 'main': ('s', b'python')})
        with tempfile.TemporaryDirectory() as folder:
            paths = signing.extract_native_payloads(archive, folder)
            self.assertEqual(len(paths), 2)
            self.assertEqual(paths[1].read_bytes(), pe_bytes(b'loader'))

    def test_rejects_archive_paths_outside_verification_directory(self):
        for name in ('../escape.dll', r'..\escape.dll', r'C:\escape.dll',
                     r'\\server\share\escape.dll', 'C:escape.dll', 'loader.dll:stream'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                with self.assertRaisesRegex(RuntimeError, 'Unsafe archive entry'):
                    signing.extract_native_payloads(FakeArchive({name: ('b', pe_bytes())}), folder)

    def test_empty_or_malformed_payload_is_not_a_successful_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(RuntimeError, 'no native dependencies'):
                signing.extract_native_payloads(FakeArchive({'main': ('s', b'python')}), folder)
            with self.assertRaisesRegex(RuntimeError, 'Invalid native archive payload'):
                signing.extract_native_payloads(FakeArchive({'bad.dll': ('b', b'bad')}), folder)

    def test_missing_configuration_refuses_release(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                signing.require_signing()

    def test_generated_specs_cover_all_launchers_and_do_not_modify_signed_payloads(self):
        self.assertEqual(len(APPLICATIONS), 7)
        for key in APPLICATIONS:
            source = spec_source(key)
            compile(source, '<generated spec>', 'exec')
            self.assertIn('strip=False, upx=False', source)
            self.assertIn('a.binaries = sign_toc(a.binaries)', source)
            self.assertIn('a.datas = sign_toc(a.datas)', source)

    @unittest.skipUnless(os.name == 'nt', 'Windows Authenticode verification')
    def test_real_verifier_rejects_unsigned_code_without_running_it(self):
        shell = shutil.which('pwsh') or shutil.which('powershell')
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder)/'never-run.ps1'
            script.write_text("throw 'this script must never execute'", encoding='utf-8')
            result = subprocess.run([shell, '-NoProfile', '-NonInteractive', '-File',
                                     str(signing.ROOT/'installer/signing/sign-files.ps1'),
                                     '-VerifyOnly', '-Files', str(script)], capture_output=True,
                                    text=True, env={**os.environ, 'SIGNING_PUBLISHER':'Test publisher'})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Untrusted or missing embedded signature', result.stderr)

    @unittest.skipUnless(os.name == 'nt', 'Windows signature-policy checks')
    def test_valid_but_test_only_certificate_is_rejected(self):
        shell = shutil.which('pwsh') or shutil.which('powershell')
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder)/'fixture.exe'
            fixture.write_bytes(pe_bytes())
            # Mock only the OS trust result to test the additional production
            # certificate restriction. No certificate or key enters any store.
            script = r'''
function Get-AuthenticodeSignature {
    param($LiteralPath)
    [pscustomobject]@{
        Status='Valid'; SignatureType='Authenticode'; TimeStamperCertificate='fixture';
        SignerCertificate=[pscustomobject]@{ Extensions=@(
            [pscustomobject]@{ Oid=[pscustomobject]@{Value='2.5.29.37'};
                EnhancedKeyUsages=@([pscustomobject]@{Value='1.3.6.1.4.1.311.10.3.13'}) }
        ) }
    }
}
& $env:TEST_SIGNING_SCRIPT -Files $env:TEST_SIGNING_FIXTURE -VerifyOnly
if (-not $?) { exit 1 }
'''
            wrapper = Path(folder)/'test-policy.ps1'
            wrapper.write_text(script, encoding='utf-8')
            result = subprocess.run([shell, '-NoProfile', '-NonInteractive', '-File', str(wrapper)],
                                    capture_output=True, text=True, env={**os.environ,
                                        'SIGNING_PUBLISHER':'Test publisher',
                                        'TEST_SIGNING_SCRIPT':str(signing.ROOT/'installer/signing/sign-files.ps1'),
                                        'TEST_SIGNING_FIXTURE':str(fixture)})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('test/lifetime-only certificate', result.stderr)


if __name__ == '__main__':
    unittest.main()
