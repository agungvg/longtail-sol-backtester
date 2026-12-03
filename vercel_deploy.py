#!/usr/bin/env python3
"""Deploy the LongTail Backtester static site to Vercel via the REST API.

Flow (per the custom.vercel connector doc):
  1. GET /v9/projects/{project}?teamId=... — check the project exists.
  2. If missing: POST /v10/projects to create it (static, no framework).
  3. Upload each file raw via POST /v2/files (x-vercel-digest: sha1).
  4. POST /v13/deployments with files=[{file, sha}, ...], target=production.
  5. Poll GET /v13/deployments/{id} until READY.

Team: Lyso's team "agungvg" (team_duhgTnn3GbPuuIxedlTAiwhM) — discovered
via GET /v2/teams. The connector doc's `rugs3` team is stale (403s).
Auth: stored custom.vercel credential via dynamic_credentials surrogate.
Never pass a token on the command line or in env.
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request, read_json_response

API = "https://api.vercel.com"
TEAM = "team_duhgTnn3GbPuuIxedlTAiwhM"  # agungvg's projects
FILES = ("index.html", "backtest.json", "results.json")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def api_call(method, path, body=None, raw=None, extra_headers=None):
    url = API + path
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(url, data=data, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    if extra_headers:
        for k, v in extra_headers.items():
            req.add_header(k, v)
    add_surrogate_to_request(req, "custom.vercel", allowed_hosts=["api.vercel.com"])
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=180) as resp:
            return resp.status, read_json_response(resp)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {"error": e.reason}


def upload(path, fname):
    with open(path, "rb") as f:
        content = f.read()
    sha1 = hashlib.sha1(content).hexdigest()
    status, uploaded = api_call("POST", f"/v2/files?teamId={TEAM}", raw=content,
                                extra_headers={"x-vercel-digest": sha1})
    print(f"upload {fname}: {len(content)} bytes, sha1={sha1} -> HTTP {status} {uploaded}",
          file=sys.stderr)
    if status != 200:
        raise RuntimeError(f"upload failed for {fname}: {uploaded}")
    return sha1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="longtail-sol-backtester")
    ap.add_argument("--dir", default="/home/hatch/workspace/hackenproof/long-tail/trading/web")
    args = ap.parse_args()

    status, proj = api_call("GET", f"/v9/projects/{args.project}?teamId={TEAM}")
    print(f"project check: HTTP {status}", file=sys.stderr)
    if status == 404:
        status, proj = api_call("POST", f"/v10/projects?teamId={TEAM}",
                                {"name": args.project, "framework": None})
        print(f"project create: HTTP {status} -> {json.dumps(proj)[:400]}", file=sys.stderr)
        if status not in (200, 201):
            return 1
    elif status != 200:
        print(f"project check failed: {proj}", file=sys.stderr)
        return 1

    files = []
    for fname in FILES:
        fpath = os.path.join(args.dir, fname)
        if not os.path.exists(fpath):
            print(f"missing file: {fpath} — run backtest.py --dump-results first", file=sys.stderr)
            return 1
        files.append({"file": fname, "sha": upload(fpath, fname)})

    body = {"name": args.project, "files": files,
            "projectSettings": {"framework": None}, "target": "production"}
    status, dep = api_call("POST", f"/v13/deployments?teamId={TEAM}", body)
    print(f"deploy: HTTP {status}", file=sys.stderr)
    if status not in (200, 201):
        print(json.dumps(dep)[:1000], file=sys.stderr)
        return 1
    dep_id, url = dep.get("id"), dep.get("url")
    print(f"DEPLOYMENT_ID={dep_id}\nURL={url}")
    for _ in range(30):
        time.sleep(10)
        try:
            _, cur = api_call("GET", f"/v13/deployments/{dep_id}?teamId={TEAM}")
        except Exception as e:
            print(f"status poll error: {e}", file=sys.stderr)
            continue
        state = cur.get("readyState") if isinstance(cur, dict) else "?"
        print(f"state: {state}", file=sys.stderr)
        if state == "READY":
            print(f"STATE=READY\nLIVE_URL=https://{url}")
            return 0
        if state in ("ERROR", "CANCELED"):
            print(f"STATE={state}: {json.dumps(cur)[:1000]}", file=sys.stderr)
            return 1
    print("STATE=TIMEOUT (deployment still building)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
