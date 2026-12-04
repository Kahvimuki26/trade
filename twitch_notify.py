import json, os, time, urllib.error, urllib.parse, urllib.request

CLIENT_ID = os.environ["TWITCH_CLIENT_ID"]
CLIENT_SECRET = os.environ["TWITCH_CLIENT_SECRET"]
NTFY_TOPIC = os.environ["NTFY_TOPIC"]
STREAMER = os.environ.get("STREAMER", "kathi")
GAMES = [g.strip().lower() for g in os.environ.get(
    "GAMES", "Marbles on Stream,Just Chatting").split(",")]
STATE_FILE = os.environ.get("STATE_FILE", "state.json")
LOOP_SECONDS = int(os.environ.get("LOOP_SECONDS", "0"))  # 0 = single check
INTERVAL = int(os.environ.get("INTERVAL", "15"))


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read() or b"{}")


def get_token():
    return http(
        "https://id.twitch.tv/oauth2/token",
        data=urllib.parse.urlencode({
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "grant_type": "client_credentials",
        }).encode(),
    )["access_token"]


def current_game(token):
    res = http(
        "https://api.twitch.tv/helix/streams?user_login=" + urllib.parse.quote(STREAMER),
        headers={"Client-Id": CLIENT_ID, "Authorization": "Bearer " + token},
    )
    streams = res.get("data", [])
    return streams[0]["game_name"] if streams else None


def notify(game):
    req = urllib.request.Request(
        "https://ntfy.sh/" + NTFY_TOPIC,
        data=f"{STREAMER} is now on {game}".encode(),
        headers={
            "Title": f"{STREAMER} switched to {game}",
            "Click": "https://www.twitch.tv/" + STREAMER,
            "Priority": "high",
            "Tags": "video_game",
        },
    )
    urllib.request.urlopen(req, timeout=20)


try:
    last = json.load(open(STATE_FILE)).get("game")
except Exception:
    last = None

token = get_token()
end = time.time() + LOOP_SECONDS
while True:
    try:
        try:
            current = current_game(token)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                token = get_token()
                current = current_game(token)
            else:
                raise
        if current and current != last and current.lower() in GAMES:
            notify(current)
            print("notified:", current, flush=True)
        last = current
    except Exception as e:
        print("error:", e, flush=True)
    if time.time() + INTERVAL >= end:
        break
    time.sleep(INTERVAL)

json.dump({"game": last}, open(STATE_FILE, "w"))
print("done; last =", last)
