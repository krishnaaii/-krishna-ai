from __future__ import annotations
import base64, json, os, re, sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
DATA, OUTPUT = ROOT / "data", ROOT / "output"
DB, CONFIG, ENV = DATA / "history.sqlite3", DATA / "config.json", ROOT / ".env"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
DEFAULT = {
    "channel_name": "US Shorts Studio",
    "niche": "High-potential US mix: AI and technology, business, science, innovation, amazing facts, consumer know-how and useful lifestyle ideas",
    "audience": "Adults in the United States",
    "style": "Faceless cinematic AI videos with a strong hook and natural American English narration",
    "text_model": "gemini-3.6-flash",
    "video_model": "gemini-omni-1.1-flash",
    "timezone": "America/New_York",
    "daily_post_time": "19:00",
    "videos_per_day": 1,
    "auto_publish": False,
    "youtube_enabled": True,
    "facebook_enabled": True,
    "graph_api_version": "v27.0"
}

def setup():
    DATA.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS videos(
        id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, topic TEXT, title TEXT,
        file_path TEXT, youtube_url TEXT, facebook_id TEXT, status TEXT)""")
        con.commit()

def load_config():
    setup()
    if CONFIG.exists():
        try:
            return {**DEFAULT, **json.loads(CONFIG.read_text(encoding="utf-8"))}
        except (OSError, json.JSONDecodeError):
            pass
    return DEFAULT.copy()

def save_config(cfg):
    setup()
    CONFIG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

def history(limit=100):
    setup()
    with sqlite3.connect(DB) as con:
        con.row_factory = sqlite3.Row
        return [dict(x) for x in con.execute("SELECT * FROM videos ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]

def client():
    load_dotenv(ENV)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Add GEMINI_API_KEY to the local .env file.")
    from google import genai
    return genai.Client(api_key=key)

def make_plan(cfg, topic_hint=""):
    recent = [x["topic"] for x in history(25)]
    prompt = f"""You are the editorial and fact-checking team for a US short-video channel.
Audience: {cfg['audience']}. Niche: {cfg['niche']}. Style: {cfg['style']}.
Topic hint: {topic_hint or 'Pick one fresh, high-interest evergreen subject for American viewers'}.
Avoid these recent topics: {json.dumps(recent)}.
Write fluent American English and US spelling. Make an 8-10 second voiceover of about 18-22 words, with a strong hook and one clear takeaway.
Return JSON with exactly: topic, title, description, script, visual_prompt, hashtags.
Use facts you are confident are true. Never invent statistics, studies, quotes or breaking-news claims.
Avoid medical, legal or personalised financial advice. Create a coherent faceless vertical 9:16 visual prompt.
No captions, logos, watermarks, trademarks or fake interfaces. Return JSON only."""
    r = client().models.generate_content(model=cfg["text_model"], contents=prompt,
        config={"response_mime_type": "application/json"})
    plan = json.loads((getattr(r, "text", None) or "").strip())
    fields = ("topic", "title", "description", "script", "visual_prompt", "hashtags")
    missing = [x for x in fields if not plan.get(x)]
    if missing:
        raise RuntimeError("AI response missing fields: " + ", ".join(missing))
    if not isinstance(plan["hashtags"], list):
        raise RuntimeError("AI hashtags must be a list.")
    return plan

def generate_video(cfg, plan):
    prompt = f"""Create a polished, faceless vertical 9:16 video for a United States audience.
Visual direction: {plan['visual_prompt']}
Use clear natural American English voiceover and speak this script accurately: {plan['script']}
Add subtle background sound below the narration. Use a compelling opening visual and coherent story.
No on-screen text, captions, logos, watermarks, copyrighted characters or recognisable commercial music."""
    result = client().interactions.create(model=cfg["video_model"], input=prompt,
        response_format={"type": "video", "aspect_ratio": "9:16", "duration": "10s"})
    data = getattr(getattr(result, "output_video", None), "data", None)
    if not data:
        raise RuntimeError("No video returned. Check Gemini Omni access and paid-tier billing.")
    content = base64.b64decode(data) if isinstance(data, str) else bytes(data)
    if len(content) < 20000:
        raise RuntimeError("Generated video file is unexpectedly small.")
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", plan["topic"]).strip("-").lower()[:36] or "short"
    path = OUTPUT / f"{stamp}-{slug}.mp4"
    path.write_bytes(content)
    path.with_suffix(".json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    return path

def youtube_service():
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    secret, token = ROOT / "client_secret.json", DATA / "youtube_token.json"
    if not secret.exists():
        raise RuntimeError("Add your Google OAuth Desktop JSON as client_secret.json.")
    creds = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES)
            creds = flow.run_local_server(port=0, open_browser=True)
        token.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)

def upload_youtube(path, plan, cfg):
    from googleapiclient.http import MediaFileUpload
    tags = [str(x).replace("#", "").strip() for x in plan["hashtags"]]
    desc = plan["description"] + "\n\n#Shorts " + " ".join("#" + re.sub(r"\s+", "", x) for x in tags[:7])
    body = {"snippet": {"title": plan["title"][:100], "description": desc[:5000],
        "tags": tags[:30], "categoryId": "27", "defaultLanguage": "en", "defaultAudioLanguage": "en-US"},
        "status": {"privacyStatus": "public" if cfg["auto_publish"] else "unlisted",
        "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
    media = MediaFileUpload(str(path), mimetype="video/mp4", chunksize=-1, resumable=True)
    req = youtube_service().videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = req.next_chunk()
    if not response.get("id"):
        raise RuntimeError("YouTube upload returned no video ID.")
    return "https://youtu.be/" + response["id"]

def upload_facebook(path, plan, cfg):
    load_dotenv(ENV)
    page = os.getenv("FACEBOOK_PAGE_ID", "").strip()
    token = os.getenv("FACEBOOK_PAGE_ACCESS_TOKEN", "").strip()
    if not page or not token:
        raise RuntimeError("Set FACEBOOK_PAGE_ID and FACEBOOK_PAGE_ACCESS_TOKEN in .env.")
    endpoint = f"https://graph.facebook.com/{cfg['graph_api_version']}/{page}/video_reels"
    start = requests.post(endpoint, data={"upload_phase": "START", "access_token": token}, timeout=60)
    start.raise_for_status()
    session = start.json()
    video_id, upload_url = session.get("video_id"), session.get("upload_url")
    if not video_id or not upload_url:
        raise RuntimeError("Facebook did not return a Reels upload session.")
    with path.open("rb") as stream:
        upload = requests.post(upload_url, headers={"Authorization": f"OAuth {token}",
            "offset": "0", "file_size": str(path.stat().st_size),
            "Content-Type": "application/octet-stream"}, data=stream, timeout=300)
    upload.raise_for_status()
    tags = " ".join("#" + re.sub(r"\s+", "", str(x).replace("#", "")) for x in plan["hashtags"][:7])
    finish = requests.post(endpoint, data={"upload_phase": "FINISH", "video_id": video_id,
        "video_state": "PUBLISHED" if cfg["auto_publish"] else "DRAFT",
        "title": plan["title"][:255], "description": plan["description"] + "\n\n" + tags,
        "is_ai_generated": "true", "access_token": token}, timeout=120)
    finish.raise_for_status()
    response = finish.json()
    if response.get("success") is False:
        raise RuntimeError("Facebook did not confirm the Reel upload.")
    return str(response.get("post_id") or video_id)

def publish(path, plan, cfg):
    result, errors = {}, []
    if cfg["youtube_enabled"]:
        try:
            result["youtube"] = upload_youtube(path, plan, cfg)
        except Exception as e:
            errors.append("YouTube: " + str(e))
    if cfg["facebook_enabled"]:
        try:
            result["facebook"] = upload_facebook(path, plan, cfg)
        except Exception as e:
            errors.append("Facebook: " + str(e))
    if not result and errors:
        raise RuntimeError(" | ".join(errors))
    if errors:
        result["warning"] = " | ".join(errors)
    status = "published" if cfg["auto_publish"] else "unlisted_or_draft"
    with sqlite3.connect(DB) as con:
        con.execute("INSERT INTO videos(created_at,topic,title,file_path,youtube_url,facebook_id,status) VALUES(?,?,?,?,?,?,?)",
            (datetime.now(ZoneInfo(cfg["timezone"])).isoformat(timespec="seconds"),
            plan["topic"], plan["title"], str(path), result.get("youtube"), result.get("facebook"), status))
        con.commit()
    return result

def create_and_publish(cfg):
    plan = make_plan(cfg)
    path = generate_video(cfg, plan)
    result = publish(path, plan, cfg)
    return plan, path, result
