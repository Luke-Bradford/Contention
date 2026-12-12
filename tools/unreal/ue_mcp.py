# Minimal client for the Unreal MCP server (Streamable HTTP, localhost only). Standard library only.
# python ue_mcp.py list | describe <toolset> | call <toolset> <tool> '<json args>' [--save out.png]
import base64
import json
import os
import sys
import urllib.request

URL = "http://127.0.0.1:8000/mcp"
TIMEOUT_S = float(os.environ.get("UE_MCP_TIMEOUT", "600"))     # a readiness check sets a few seconds; an import may take minutes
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
    with opener.open(req, timeout=TIMEOUT_S) as r:
        _session = r.headers.get("Mcp-Session-Id") or _session
        body = r.read().decode("utf-8", "replace")
        ctype = r.headers.get("Content-Type", "")
    if not expect_reply or not body.strip():
        return None
    if "text/event-stream" in ctype:
        # a stream may carry progress notifications before or after the reply: take the message that answers this request
        messages = [json.loads(line[5:].strip()) for line in body.splitlines() if line.startswith("data:") and line[5:].strip()]
        for m in messages:
            if isinstance(m, dict) and m.get("id") == payload.get("id") and ("result" in m or "error" in m):
                return m
        return None
    return json.loads(body)


def rpc(method, params=None):
    global _id
    _id += 1
    out = _post({"jsonrpc": "2.0", "id": _id, "method": method, "params": params or {}})
    if out is None:
        raise RuntimeError(f"no reply to {method} (request id {_id}): the server answered, but no message in its reply carried this id")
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
    return not result.get("isError")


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
        ok = True
    elif args[0] == "list":
        ok = show(tool("list_toolsets", {}))
    elif args[0] == "describe":
        ok = show(tool("describe_toolset", json.loads(args[1]) if args[1].startswith("{") else {"toolset_name": args[1]}))
    elif args[0] == "call":
        ok = show(tool("call_tool", json.loads(args[1])), save)
    elif args[0] == "raw":
        ok = show(tool(args[1], json.loads(args[2]) if len(args) > 2 else {}), save)
    else:
        sys.exit(f"unknown command {args[0]!r}")
    sys.exit(0 if ok else 1)
