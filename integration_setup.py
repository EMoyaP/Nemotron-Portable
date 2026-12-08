"""Print a reviewable CBM config, no install or project mutation."""
import argparse
import json
from pathlib import Path
from mcp_compat import verify_pin

def graph_config(executable,sha):
    path=Path(executable)
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise ValueError("Use the absolute path of a verified installed executable.")
    path=path.resolve()
    verify_pin(path,sha)
    return {"mcpServers":{"codebase-memory":{"type":"stdio","command":str(path),"args":[],"ugia_sha256":sha.lower()}}}

def main():
    p=argparse.ArgumentParser(description="Print optional Codebase Memory MCP configuration. Never installs or writes.")
    p.add_argument("--codebase-memory",required=True)
    p.add_argument("--sha256",required=True,help="Trusted publisher-verified executable hash")
    a=p.parse_args()
    print(json.dumps(graph_config(a.codebase_memory,a.sha256),ensure_ascii=False,indent=2))
if __name__=="__main__":main()
