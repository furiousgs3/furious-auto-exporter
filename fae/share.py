"""Share a render to a Discord channel through a webhook (Channel settings > Integrations >
Webhooks > New Webhook > Copy Webhook URL). Nothing is sent anywhere else."""
import json, re, uuid
from pathlib import Path
import urllib.request

LIMIT = 9_500_000          # Discord's upload limit without Nitro is 10 MB
_HOOK = re.compile(r"^https://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/webhooks/\d+/[\w-]+$")


def valid_webhook(url):
    return bool(_HOOK.match((url or "").strip()))


def shrink(path):
    """A copy small enough for Discord: big PNGs become a high quality JPG. Returns the file to send."""
    p = Path(path)
    if p.stat().st_size <= LIMIT or p.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        return p
    from PySide6.QtGui import QImage
    img = QImage(str(p))
    out = p.with_name(p.stem + "_discord.jpg")
    for quality in (92, 85, 75):
        img.save(str(out), "JPG", quality)
        if out.stat().st_size <= LIMIT:
            return out
    small = img.scaledToWidth(img.width() // 2)
    small.save(str(out), "JPG", 85)
    return out


def post(webhook, path, text=""):
    """Uploads one file with an optional message. Raises RuntimeError with Discord's answer on failure."""
    if not valid_webhook(webhook):
        raise RuntimeError("That is not a Discord webhook link")
    f = shrink(path)
    if f.stat().st_size > LIMIT:
        raise RuntimeError("The file is over Discord's 10 MB limit")
    boundary = uuid.uuid4().hex
    payload = json.dumps({"content": text[:1900]})
    body = b"".join([
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\n"
        f"Content-Type: application/json\r\n\r\n{payload}\r\n".encode(),
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"files[0]\"; filename=\"{f.name}\"\r\n"
        f"Content-Type: application/octet-stream\r\n\r\n".encode(),
        f.read_bytes(), f"\r\n--{boundary}--\r\n".encode()])
    req = urllib.request.Request(webhook.strip(), data=body, method="POST", headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}", "User-Agent": "FuriousAutoExporter"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Discord said {e.code}: {e.read()[:200].decode(errors='replace')}")
