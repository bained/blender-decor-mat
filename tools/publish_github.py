"""Publish the add-on to GitHub: push files and create a release with the zip asset.

Requires a GitHub token with ``repo`` scope (classic) or ``Contents: read/write``
(fine-grained):

    set GH_TOKEN=ghp_xxxxxxxxxxxxxxxx
    python tools/publish_github.py

What it does:

1. reads the version from ``decor_material_addon/__init__.py``,
2. uploads/updates every tracked file on the default branch,
3. creates (or reuses) the tag ``v<version>``,
4. creates the release and attaches ``dist/decor_material_addon-<version>.zip``.
"""

import base64
import json
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON_DIR = os.path.join(ROOT, "decor_material_addon")
DIST_DIR = os.path.join(ROOT, "dist")

OWNER = "bained"
REPO = "blender-decor-mat"
API = "https://api.github.com"

# Never uploaded: VCS/CI internals and local test artefacts.
SKIP_NAMES = {".git", "__pycache__"}
SKIP_SUFFIXES = (".pyc", ".pyo", ".blend1")
SKIP_PATHS = {
    "tests/test_results.txt",
    "decor_material.py",  # legacy reference script, kept locally only
    ".gh_token",          # local secret, never pushed
}


def token():
    value = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not value:
        print("ERROR: set GH_TOKEN (or GITHUB_TOKEN) to a token with repo access.")
        sys.exit(2)
    return value


def request(method, url, data=None, raw=None, content_type="application/json"):
    headers = {
        "Authorization": "Bearer %s" % token(),
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "decor-material-publisher",
    }
    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")
    elif raw is not None:
        body = raw
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req) as response:
            payload = response.read()
            return json.loads(payload) if payload else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError("%s %s -> %s: %s" % (method, url, exc.code, detail[:400]))


def read_version():
    path = os.path.join(ADDON_DIR, "__init__.py")
    with open(path, encoding="utf-8") as handle:
        source = handle.read()
    marker = '"version":'
    start = source.index(marker) + len(marker)
    end = source.index(")", start) + 1
    parts = source[start:end].strip().strip("()").replace(" ", "").split(",")
    return tuple(int(part) for part in parts)


def iter_files():
    """Yield (repo_path, absolute_path) for every file that belongs in the repo."""
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_NAMES)
        for name in sorted(filenames):
            if name.endswith(SKIP_SUFFIXES):
                continue
            # Skip local scratch files (probe logs, payloads, token file...).
            if name.startswith("_"):
                continue
            absolute = os.path.join(dirpath, name)
            relative = os.path.relpath(absolute, ROOT).replace("\\", "/")
            if relative in SKIP_PATHS or relative.startswith("tests/output/"):
                continue
            yield relative, absolute


def repo_info():
    return request("GET", "%s/repos/%s/%s" % (API, OWNER, REPO))


def current_sha(path, branch):
    try:
        data = request("GET", "%s/repos/%s/%s/contents/%s?ref=%s" % (API, OWNER, REPO, path, branch))
    except RuntimeError:
        return None
    return data.get("sha") if isinstance(data, dict) else None


def upsert_file(path, absolute, branch, message):
    with open(absolute, "rb") as handle:
        raw = handle.read()
    payload = {
        "message": message,
        "content": base64.b64encode(raw).decode("ascii"),
        "branch": branch,
    }
    sha = current_sha(path, branch)
    if sha:
        payload["sha"] = sha
    request("PUT", "%s/repos/%s/%s/contents/%s" % (API, OWNER, REPO, path), data=payload)
    return bool(sha)


def ensure_release(tag, title, body, asset_path):
    try:
        release = request("GET", "%s/repos/%s/%s/releases/tags/%s" % (API, OWNER, REPO, tag))
        print("Release %s already exists: %s" % (tag, release.get("html_url")))
    except RuntimeError:
        release = request("POST", "%s/repos/%s/%s/releases" % (API, OWNER, REPO), data={
            "tag_name": tag,
            "target_commitish": "main",
            "name": title,
            "body": body,
            "draft": False,
            "prerelease": False,
        })
        print("Created release %s: %s" % (tag, release.get("html_url")))

    upload_url = release["upload_url"].split("{")[0]
    name = os.path.basename(asset_path)
    for asset in release.get("assets", []):
        if asset.get("name") == name:
            request("DELETE", "%s/repos/%s/%s/releases/assets/%s" % (
                API, OWNER, REPO, asset["id"]))
            print("Removed previous asset %s" % name)

    with open(asset_path, "rb") as handle:
        raw = handle.read()
    try:
        request("POST", "%s?name=%s" % (upload_url, name), raw=raw, content_type="application/zip")
        print("Uploaded %s" % name)
    except RuntimeError as exc:
        print("WARNING: could not upload the asset: %s" % exc)
    return release


def read_release_notes():
    path = os.path.join(ROOT, "docs", "RELEASE_NOTES_v1.0.0.md")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    return "See the README for details."


def main():
    version = read_version()
    tag = "v" + ".".join(str(part) for part in version)
    info = repo_info()
    branch = info.get("default_branch", "main")
    print("Repository: %s (default branch: %s)" % (info.get("full_name"), branch))

    added = updated = 0
    for path, absolute in iter_files():
        message = "Update %s for %s" % (path, tag)
        if upsert_file(path, absolute, branch, message):
            updated += 1
            print("  updated  %s" % path)
        else:
            added += 1
            print("  added    %s" % path)
    print("Files: %d added, %d updated" % (added, updated))

    zip_name = "decor_material_addon-%s.zip" % ".".join(str(part) for part in version)
    zip_path = os.path.join(DIST_DIR, zip_name)
    if not os.path.isfile(zip_path):
        print("ERROR: %s is missing - run tools/make_zip.py first" % zip_path)
        return 1

    ensure_release(tag, "Decor Material %s" % ".".join(str(p) for p in version),
                   read_release_notes(), zip_path)
    print("\nDone: https://github.com/%s/%s/releases/tag/%s" % (OWNER, REPO, tag))
    return 0


if __name__ == "__main__":
    sys.exit(main())

