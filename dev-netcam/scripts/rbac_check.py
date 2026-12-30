#!/usr/bin/env python3
"""End-to-end permission check against a running console. Needs at least one camera.

    python3 scripts/rbac_check.py http://127.0.0.1:8083 .env

It creates a temporary user, checks what that user can reach, then deletes it.
"""
import http.cookiejar
import json
import secrets
import sys
import urllib.error
import urllib.request


def client(base):
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(method, url, body=None):
        request = urllib.request.Request(base + "/api/v1" + url, method=method,
                                         data=None if body is None else json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
        try:
            with opener.open(request, timeout=20) as response:
                raw = response.read() if "json" in response.headers.get("content-type", "") else b""
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            return error.code, None
    return call


def main(base, env_file):
    env = dict(line.strip().split("=", 1) for line in open(env_file)
               if "=" in line and not line.startswith("#"))
    failed = 0

    def check(label, got, want):
        nonlocal failed
        failed += got != want
        print(f"{'PASS' if got == want else 'FAIL'}  {label} (got {got}, want {want})")

    admin, user = client(base), client(base)
    check("admin login", admin("POST", "/login", {"username": env.get("ADMIN_USER", "admin"),
                                                  "password": env["ADMIN_PASSWORD"]})[0], 200)
    cameras = admin("GET", "/cameras")[1]
    if not cameras:
        sys.exit("Add a camera first.")
    camera = cameras[0]
    name, password = "rbactest" + secrets.token_hex(3), secrets.token_hex(12)
    status, created = admin("POST", "/users", {"username": name, "password": password})
    check("admin creates user", status, 201)
    uid = created["id"]
    try:
        check("user login", user("POST", "/login", {"username": name, "password": password})[0], 200)
        check("no assignment: camera list is empty", user("GET", "/cameras")[1], [])
        check("no assignment: no recordings", user("GET", "/recordings")[1]["total"], 0)
        check("no assignment: live is hidden", user("GET", f"/live/{camera['path']}/index.m3u8")[0], 404)
        check("user cannot list users", user("GET", "/users")[0], 403)
        check("user cannot see storage", user("GET", "/storage")[0], 403)
        check("user cannot delete a camera", user("DELETE", f"/cameras/{camera['id']}")[0], 403)
        check("user cannot grant self", user("PUT", f"/users/{uid}/cameras", [])[0], 403)

        for role in ("viewer", "operator"):
            check(f"admin assigns {role}", admin("PUT", f"/users/{uid}/cameras",
                                                [{"camera_id": camera["id"], "role": role}])[0], 204)
            mine = user("GET", "/cameras")[1]
            check(f"{role}: sees exactly one camera", [c["id"] for c in mine], [camera["id"]])
            check(f"{role}: no ingest URLs", "urls" in mine[0], False)
            body = {"name": camera["name"], "notes": camera["notes"]}
            check(f"{role}: edit name and notes", user("PATCH", f"/cameras/{camera['id']}/info", body)[0],
                  204 if role == "operator" else 404)
            items = user("GET", f"/recordings?camera_id={camera['id']}")[1]["items"]
            done = [r for r in items if r["complete"]]
            if done:
                check(f"{role}: download", user("GET", f"/recordings/{done[0]['id']}/file?download=true")[0],
                      200 if role == "operator" else 404)
            else:
                print(f"SKIP  {role}: download (no finished recording yet)")

        admin("PATCH", f"/users/{uid}", {"enabled": False})
        check("disabled user's session ends", user("GET", "/cameras")[0], 401)
    finally:
        check("cleanup: delete test user", admin("DELETE", f"/users/{uid}")[0], 204)
    sys.exit(f"{failed} check(s) failed" if failed else 0)


if __name__ == "__main__":
    main(sys.argv[1].rstrip("/"), sys.argv[2])
