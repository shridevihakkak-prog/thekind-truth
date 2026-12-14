#!/usr/bin/env python3
"""@thekind.truth auto-poster: two posts a day (morning + evening, IST).

Works through queue.json in order. A pointer in state.json says what is next,
so a delayed or duplicate trigger can never skip, repeat or reorder a post.

Guards (it exits rather than embarrass you):
  - queue status must be "approved"
  - a slot opens at its hour (08:00 / 20:00 IST); at most 2 posts per IST day
  - at least MIN_GAP_MINUTES since the last post
  - queue finished -> exits non-zero so the run shows red and you notice
  - image URL must answer 200 before Instagram is asked to fetch it

Env: IG_ACCESS_TOKEN (GitHub secret). Optional FORCE=1 posts the next item now.
"""
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

GRAPH = "https://graph.instagram.com"
SLOT_HOURS_IST = [8, 20]
MIN_GAP_MINUTES = 240
HERE = os.path.dirname(os.path.abspath(__file__))


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


def post(path, data):
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(GRAPH + "/" + path, data=body, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit("Instagram API error %s: %s" % (e.code, e.read().decode()[:500]))


def load(name, default=None):
    p = os.path.join(HERE, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def main():
    queue = load("queue.json")
    captions = load("captions.json")
    state = load("state.json", {"next_index": 0, "day": "", "posted_today": 0, "last_post_utc": "", "log": []})

    if queue.get("status") != "approved":
        print("Queue status is %r, not 'approved'. Nothing posted." % queue.get("status"))
        return 0

    now_utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    ist = now_utc + datetime.timedelta(hours=5, minutes=30)
    today = ist.strftime("%Y-%m-%d")
    if state["day"] != today:
        state["day"], state["posted_today"] = today, 0

    forced = os.environ.get("FORCE", "") == "1"
    if not forced:
        if state["posted_today"] >= len(SLOT_HOURS_IST):
            print("Both slots already posted today.")
            return 0
        opens = SLOT_HOURS_IST[state["posted_today"]]
        if ist.hour < opens:
            print("Next slot opens %02d:00 IST (now %s). Nothing to do." % (opens, ist.strftime("%H:%M")))
            return 0
        if state["last_post_utc"]:
            last = datetime.datetime.strptime(state["last_post_utc"], "%Y-%m-%d %H:%M")
            gap = (now_utc - last).total_seconds() / 60
            if gap < MIN_GAP_MINUTES:
                print("Only %.0f min since last post (need %d)." % (gap, MIN_GAP_MINUTES))
                return 0

    items = queue["items"]
    i = state["next_index"]
    if i >= len(items):
        print("::error::Queue finished. Add the next batch to queue.json.")
        return 1

    item_id = items[i]
    image_url = queue["image_base"].rstrip("/") + "/" + item_id + ".jpg"
    caption = captions[item_id]

    try:
        with urllib.request.urlopen(urllib.request.Request(image_url, method="HEAD"), timeout=30) as r:
            if r.status != 200:
                raise SystemExit("Image not reachable (%s): %s" % (r.status, image_url))
    except urllib.error.URLError as e:
        raise SystemExit("Image not reachable: %s (%s)" % (image_url, e))

    token = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    if not token:
        print("No IG_ACCESS_TOKEN secret yet. Waiting quietly; see SETUP.md step 2.")
        return 0
    print("Posting %s (%d/%d)" % (item_id, i + 1, len(items)))
    created = post("me/media", {"image_url": image_url, "caption": caption, "access_token": token})
    cid = created["id"]
    for _ in range(15):
        st = get(GRAPH + "/" + cid + "?fields=status_code&access_token=" + token)
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            raise SystemExit("Container error: %s" % st)
        time.sleep(5)
    pub = post("me/media_publish", {"creation_id": cid, "access_token": token})
    print("Published:", pub)

    stamp = now_utc.strftime("%Y-%m-%d %H:%M")
    state["next_index"] = i + 1
    state["posted_today"] += 0 if forced else 1
    state["last_post_utc"] = stamp
    state["log"] = (state.get("log", []) + [{"id": item_id, "media_id": pub.get("id"), "utc": stamp,
                                              "forced": forced}])[-200:]
    json.dump(state, open(os.path.join(HERE, "state.json"), "w"), indent=1)
    remaining = len(items) - state["next_index"]
    print("Done. %d left in queue (~%d days)." % (remaining, remaining // 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
