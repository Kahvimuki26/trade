import json, os, sys, urllib.parse, urllib.request

CLIENT_ID = os.environ["TWITCH_CLIENT_ID"]
CLIENT_SECRET = os.environ["TWITCH_CLIENT_SECRET"]
NTFY_TOPIC = os.environ["NTFY_TOPIC"]
STREAMER = os.environ.get("STREAMER", "kathi")
GAMES = [g.strip().lower() for g in os.environ.get(
    "GAMES", "Marbles on Stream,Just Chatting").split(",")]
STATE_FILE = os.environ.get("STATE_FILE", "state.json")


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read() or b"{}")


token = http(
    "https://id.twitch.tv/oauth2/token",
    data=urllib.parse.urlencode({
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "grant_type": "client_credentials",
    }).encode(),
)["access_token"]

res = http(
    "https://api.twitch.tv/helix/streams?user_login=" + urllib.parse.quote(STREAMER),
    headers={"Client-Id": CLIENT_ID, "Authorization": "Bearer " + token},
)
streams = res.get("data", [])
current = streams[0]["game_name"] if streams else None

try:
    last = json.load(open(STATE_FILE)).get("game")
except Exception:
    last = None

if current and current != last and current.lower() in GAMES:
    url = "https://www.twitch.tv/" + STREAMER
    req = urllib.request.Request(
        "https://ntfy.sh/" + NTFY_TOPIC,
        data=f"{STREAMER} is now on {current}".encode(),
        headers={
            "Title": f"{STREAMER} switched to {current}",
            "Click": url,
            "Priority": "high",
            "Tags": "video_game",
        },
    )
    urllib.request.urlopen(req, timeout=20)
    print("notified:", current)
else:
    print("no notification; current =", current, "last =", last)

json.dump({"game": current}, open(STATE_FILE, "w"))
