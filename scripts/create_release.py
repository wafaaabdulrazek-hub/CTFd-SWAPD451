# Creates the "CTFd v2.0" release on GitHub and uploads the ZIP to it.
import json
import os
import urllib.error
import urllib.request

REPO = "wafaaabdulrazek-hub/CTFd-SWAPD451"
API = "https://api.github.com/repos/" + REPO
TOKEN = os.environ["GH_TOKEN"]


def call(method, url, data=None, content_type="application/json"):
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "token " + TOKEN,
        "Accept": "application/vnd.github+json",
        "Content-Type": content_type,
    })
    with urllib.request.urlopen(req) as r:
        body = r.read()
        return json.loads(body) if body else {}


# 1. Delete an old v2.0 release if one exists (so we can run it again safely)
try:
    old = call("GET", API + "/releases/tags/v2.0")
    call("DELETE", API + "/releases/" + str(old["id"]))
except urllib.error.HTTPError:
    pass

# 2. Create the release, using RELEASE_NOTES.md as its text
notes = open("RELEASE_NOTES.md").read() if os.path.exists("RELEASE_NOTES.md") else "CTFd v2.0"
release = call("POST", API + "/releases", json.dumps({
    "tag_name": "v2.0", "name": "CTFd v2.0", "body": notes,
}).encode())

# 3. Upload the ZIP to the release
upload_url = release["upload_url"].split("{")[0] + "?name=ctfd-v2.0.zip"
call("POST", upload_url, open("ctfd-v2.0.zip", "rb").read(), "application/zip")

print("Release created:", release["html_url"])
