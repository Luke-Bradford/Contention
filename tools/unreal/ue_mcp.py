# Minimal client for the Unreal MCP server (Streamable HTTP, localhost only). Standard library only.
# python ue_mcp.py list | describe <toolset> | call <toolset> <tool> '<json args>' [--save out.png]
import base64
import json
import sys
import urllib.request

URL = "http://127.0.0.1:8000/mcp"
_session = None
_id = 0


def _post(payload, expect_reply=True):
    global _session
    req = urllib.request.Request(URL, data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/event-stream")
    if _session:
        req.add_header("Mcp-Session-Id", _session)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # never through a proxy
    with opener.open(req, timeout=600) as r:
        _session = r.headers.get("Mcp-Session-Id") or _session
        body = r.read().decode("utf-8", "replace")
        ctype = r.headers.get("Content-Type", "")
    if not expect_reply or not body.strip():
        return None
    if "text/event-stream" in ctype:
        last = None
        for line in body.splitlines():
            if line.startswith("data:"):
                last = json.loads(line[5:].strip())
        return last
    return json.loads(body)


def rpc(method, params=None):
    global _id
    _id += 1
    out = _post({"jsonrpc": "2.0", "id": _id, "method": method, "params": params or {}})
    if out is None:
        raise RuntimeError(f"no reply to {method}")
    if "error" in out:
        raise RuntimeError(json.dumps(out["error"]))
    return out["result"]


def connect():
    rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "contention-bench", "version": "0.1"}})
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, expect_reply=False)


def tool(name, arguments):
    return rpc("tools/call", {"name": name, "arguments": arguments})


def show(result, save=None):
    for i, c in enumerate(result.get("content", [])):
        if c.get("type") == "image":
            path = save or f"mcp_image_{i}.png"
            with open(path, "wb") as f:
                f.write(base64.b64decode(c["data"]))
            print(f"[image saved {path}]")
        else:
            text = c.get("text", json.dumps(c))
            try:
                img = json.loads(text)["returnValue"]["image"]
                path = save or f"mcp_image_{i}.png"
                with open(path, "wb") as f:
                    f.write(base64.b64decode(img["data"]))
                print(f"[image saved {path}]")
            except Exception:
                print(text)
    if result.get("isError"):
        print("[tool reported an error]")


if __name__ == "__main__":
    args = sys.argv[1:]
    save = None
    if "--save" in args:
        k = args.index("--save")
        save = args[k + 1]
        del args[k:k + 2]
    connect()
    if args[0] == "tools":
        print(json.dumps(rpc("tools/list"), indent=1)[:6000])
    elif args[0] == "list":
        show(tool("list_toolsets", {}))
    elif args[0] == "describe":
        show(tool("describe_toolset", json.loads(args[1]) if args[1].startswith("{") else {"toolset_name": args[1]}))
    elif args[0] == "call":
        show(tool("call_tool", json.loads(args[1])), save)
    elif args[0] == "raw":
        show(tool(args[1], json.loads(args[2]) if len(args) > 2 else {}), save)
