"""Build-time only: verified xterm.js 5.5.0 distribution; no npm scripts or runtime downloads."""
import base64
import hashlib
import io
from pathlib import Path
import tarfile
import urllib.request

URL="https://registry.npmjs.org/@xterm/xterm/-/xterm-5.5.0.tgz"
INTEGRITY="hqJHYaQb5OptNunnyAnkHyM8aCjZ1MEIDTQu1iIbbTD/xops91NB5yq1ZK/dC2JDbVWtF23zUtl9JE2NqwT87A=="
LIMIT=8*1024*1024
FILES={"package/lib/xterm.js":"xterm.js","package/css/xterm.css":"xterm.css","package/LICENSE":"LICENSE.xterm.txt"}

def unpack(raw,integrity=INTEGRITY):
    if len(raw)>LIMIT or base64.b64encode(hashlib.sha512(raw).digest()).decode("ascii")!=integrity:
        raise ValueError("xterm package integrity mismatch.")
    result={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as archive:
        for member in archive:
            if member.name not in FILES:continue
            if not member.isfile() or not 0<member.size<=LIMIT or FILES[member.name] in result:
                raise ValueError("Invalid xterm distribution member.")
            with archive.extractfile(member) as source:result[FILES[member.name]]=source.read()
    if set(result)!=set(FILES.values()):raise ValueError("Incomplete xterm distribution.")
    return result

def main():
    with urllib.request.urlopen(URL,timeout=60) as response:
        if response.geturl()!=URL:raise ValueError("Unexpected package redirect.")
        raw=response.read(LIMIT+1)
    assets=unpack(raw)
    target=Path(__file__).resolve().parents[1]/"static"/"vendor"
    target.mkdir(parents=True,exist_ok=True)
    for name,data in assets.items():
        (target/name).write_bytes(data)
    print("Verified xterm.js 5.5.0; local assets and MIT license staged.")
if __name__=="__main__":main()
