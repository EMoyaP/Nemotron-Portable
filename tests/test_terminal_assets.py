import base64
import hashlib
import importlib.util
import io
from pathlib import Path
import tarfile
import unittest

spec=importlib.util.spec_from_file_location("terminal_assets",Path(__file__).resolve().parents[1]/"installer"/"provision-terminal-assets.py")
assets=importlib.util.module_from_spec(spec);spec.loader.exec_module(assets)

def package(names):
    file=io.BytesIO()
    with tarfile.open(fileobj=file,mode="w:gz") as t:
        for name in names:
            data=b"fixture";info=tarfile.TarInfo(name);info.size=len(data)
            t.addfile(info,io.BytesIO(data))
    raw=file.getvalue()
    return raw,base64.b64encode(hashlib.sha512(raw).digest()).decode("ascii")

class AssetTests(unittest.TestCase):
    def test_extract_only_known_files(self):
        raw,digest=package([*assets.FILES,"../../not-extracted"])
        self.assertEqual(set(assets.unpack(raw,digest)),set(assets.FILES.values()))
    def test_hash_and_missing_members(self):
        raw,digest=package(["package/lib/xterm.js"])
        with self.assertRaises(ValueError):assets.unpack(raw,"wrong")
        with self.assertRaises(ValueError):assets.unpack(raw,digest)
if __name__=="__main__":unittest.main()
