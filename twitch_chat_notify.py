"""Watch a Twitch chat (anonymous, read-only) and push to ntfy when a keyword shows up."""
import os, random, re, socket, ssl, time, urllib.request

NTFY_TOPIC = os.environ["NTFY_TOPIC"]
NTFY_URL = os.environ.get("NTFY_URL", "https://ntfy.sh").rstrip("/")
CHANNELS = [c.strip().lower().lstrip("#") for c in os.environ["CHANNELS"].split(",") if c.strip()]
WORDS = [w.strip() for w in os.environ["WORDS"].split(",") if w.strip()]
COOLDOWN = int(os.environ.get("COOLDOWN", "120"))        # min seconds between pushes
LOOP_SECONDS = int(os.environ.get("LOOP_SECONDS", "0"))  # 0 = run forever
HOST = os.environ.get("IRC_HOST", "irc.chat.twitch.tv")
PORT = int(os.environ.get("IRC_PORT", "6697"))
USE_TLS = os.environ.get("IRC_TLS", "1") == "1"

# whole-word match, case-insensitive
PATTERN = re.compile(
    r"(?<![\w!])(" + "|".join(re.escape(w).replace(r"\ ", r"\s+") for w in WORDS) + r")(?!\w)", re.I)

last_push = {}  # per channel


def notify(channel, word, user, text):
    req = urllib.request.Request(
        f"{NTFY_URL}/{NTFY_TOPIC}",
        data=f"{user}: {text}"[:300].encode("utf-8"),
        headers={
            "Title": f"{channel} chat: {word}",
            "Click": "https://www.twitch.tv/" + channel,
            "Priority": "high",
            "Tags": "speech_balloon",
        },
    )
    urllib.request.urlopen(req, timeout=20)


def parse(line):
    """Return (channel, user, text) for a PRIVMSG line, else None."""
    tags = {}
    if line.startswith("@"):
        raw, line = line.split(" ", 1)
        tags = dict(t.split("=", 1) for t in raw[1:].split(";") if "=" in t)
    m = re.match(r":([^!]+)![^ ]+ PRIVMSG #([^ ]+) :(.*)", line)
    if not m:
        return None
    return m.group(2).lower(), tags.get("display-name") or m.group(1), m.group(3)


def handle(line, sock):
    if line.startswith("PING"):
        sock.sendall(("PONG" + line[4:] + "\r\n").encode())
        return
    if "RECONNECT" in line.split(" ")[:3]:
        raise ConnectionError("server asked to reconnect")
    msg = parse(line)
    if not msg:
        return
    channel, user, text = msg
    m = PATTERN.search(text)
    if m and time.time() - last_push.get(channel, 0) >= COOLDOWN:
        last_push[channel] = time.time()
        try:
            notify(channel, m.group(1).lower(), user, text)
            print("notified", flush=True)
        except Exception as e:
            print("ntfy error:", e, flush=True)


def session(end):
    raw = socket.create_connection((HOST, PORT), timeout=30)
    sock = ssl.create_default_context().wrap_socket(raw, server_hostname=HOST) if USE_TLS else raw
    sock.sendall(b"CAP REQ :twitch.tv/tags\r\n")
    sock.sendall(b"PASS SCHMOOPIIE\r\n")
    sock.sendall(f"NICK justinfan{random.randint(10000, 99999)}\r\n".encode())
    for ch in CHANNELS:
        sock.sendall(f"JOIN #{ch}\r\n".encode())
    print(f"joined {len(CHANNELS)} channel(s)", flush=True)
    buf = b""
    try:
        while time.time() < end:
            sock.settimeout(min(60, max(1, end - time.time())))
            try:
                data = sock.recv(4096)
            except socket.timeout:
                continue
            if not data:
                raise ConnectionError("connection closed")
            buf += data
            while b"\r\n" in buf:
                line, buf = buf.split(b"\r\n", 1)
                handle(line.decode("utf-8", "replace"), sock)
    finally:
        sock.close()


end = time.time() + LOOP_SECONDS if LOOP_SECONDS > 0 else float("inf")
while time.time() < end:
    try:
        session(end)
    except Exception as e:
        print("error:", e, flush=True)
        time.sleep(5)
print("done")
