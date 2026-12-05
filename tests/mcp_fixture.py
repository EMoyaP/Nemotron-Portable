import json,sys
for line in sys.stdin:
    r=json.loads(line)
    if "id" not in r:continue
    method=r["method"]
    if method=="initialize":result={"protocolVersion":"2025-11-25","capabilities":{"tools":{}},"serverInfo":{"name":"fixture","version":"1"}}
    elif method=="tools/list":result={"tools":[{"name":"qa_echo","description":"Echo test","inputSchema":{"type":"object","properties":{"message":{"type":"string"}}}}]}
    elif method=="tools/call":result={"content":[{"type":"text","text":r["params"]["arguments"]["message"]}]}
    else:result={}
    print(json.dumps({"jsonrpc":"2.0","id":r["id"],"result":result}),flush=True)
