import json, os
from datetime import datetime
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv
from engine import ROOT, OUTPUT, load_config, save_config, history, make_plan, generate_video, publish

load_dotenv(ROOT / ".env")
cfg = load_config()
st.set_page_config(page_title="US Shorts Studio", page_icon="🎬", layout="wide")
st.markdown("""
<style>
.stApp{background:radial-gradient(ellipse at 10% 0%,#183047 0%,#0b111b 52%,#080d14 100%)}
[data-testid="stSidebar"]{background:#101a27;border-right:1px solid #26394e}
.block-container{max-width:1320px;padding-top:2rem}
.hero{padding:26px;border:1px solid #29455d;border-radius:20px;background:linear-gradient(110deg,#153e54,#172337)}
.hero h1{color:#f4f8fb;font-size:2.1rem;margin:.3rem 0}.hero p{color:#b7cad8;margin:0}
</style>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("## 🎬 US Shorts Studio")
    st.caption("AI video workspace · United States")
    page = st.radio("Workspace", ["Dashboard", "Create Video", "Video Library", "Settings"])
    st.divider()
    st.write(("🟢 " if os.getenv("GEMINI_API_KEY") else "🟠 ") + "Gemini API")
    st.write(("🟢 " if (ROOT / "client_secret.json").exists() else "🟠 ") + "YouTube OAuth")
    st.write(("🟢 " if (os.getenv("FACEBOOK_PAGE_ID") and os.getenv("FACEBOOK_PAGE_ACCESS_TOKEN")) else "🟠 ") + "Facebook Page")

for key, default in (("plan", None), ("video_path", None), ("publish_result", None)):
    if key not in st.session_state: st.session_state[key] = default

if page == "Dashboard":
    rows = history()
    st.markdown("<div class='hero'><div style='color:#7de0c5;letter-spacing:.15em;font-size:.75rem'>UNITED STATES · CREATOR WORKSPACE</div><h1>Make once. Publish everywhere.</h1><p>AI ideas, scripts, videos and publishing for YouTube Shorts and Facebook Reels.</p></div>", unsafe_allow_html=True)
    cols = st.columns(4)
    metrics = [("Videos created", len(rows)), ("YouTube uploads", sum(bool(x["youtube_url"]) for x in rows)), ("Facebook Reels", sum(bool(x["facebook_id"]) for x in rows)), ("Daily target", "1 video")]
    for col, (label, value) in zip(cols, metrics): col.metric(label, value)
    st.subheader("Your configured channel")
    st.write("Audience: " + cfg["audience"])
    st.write("Niche mix: " + cfg["niche"])
    st.write("Style: " + cfg["style"])
    st.write("Schedule: Daily at " + cfg["daily_post_time"] + " · " + cfg["timezone"])
    st.info("Public publishing is OFF by default. Test uploads are Unlisted on YouTube and Draft on Facebook.")
    st.subheader("Recent videos")
    if rows:
        st.dataframe([{"Created": x["created_at"][:19], "Topic": x["topic"], "Title": x["title"], "Status": x["status"], "YouTube": x["youtube_url"] or "-", "Facebook": x["facebook_id"] or "-"} for x in rows[:10]], use_container_width=True, hide_index=True)
    else: st.caption("No videos yet. Open Create Video to make the first one.")

elif page == "Create Video":
    st.title("Create a new US short")
    hint = st.text_input("Topic hint (optional)", placeholder="Example: Why airplane windows are round")
    if st.button("Generate script and concept", type="primary"):
        with st.spinner("Creating an American English script and concept..."):
            try:
                st.session_state.plan = make_plan(cfg, hint)
                st.session_state.video_path = None
                st.session_state.publish_result = None
            except Exception as exc: st.error(str(exc))
    plan = st.session_state.plan
    if plan:
        st.divider()
        st.subheader(plan["title"])
        st.caption("Topic: " + plan["topic"])
        st.markdown("Narration script")
        st.write(plan["script"])
        with st.expander("Visual direction and social metadata"):
            st.write(plan["visual_prompt"])
            st.write(plan["description"])
            st.write("Hashtags: " + " · ".join(plan["hashtags"]))
        if st.button("Generate faceless AI video", type="primary", use_container_width=True):
            with st.spinner("Generating with Gemini Omni. Duration and cost depend on API output..."):
                try: st.session_state.video_path = str(generate_video(cfg, plan))
                except Exception as exc: st.error(str(exc))
        if st.session_state.video_path:
            path = Path(st.session_state.video_path)
            st.success("Video generated. Review before publishing.")
            st.video(path.read_bytes())
            st.download_button("Download MP4", path.read_bytes(), file_name=path.name, mime="video/mp4")
            st.caption("Auto-publish OFF: YouTube uploads Unlisted and Facebook Reels as Draft.")
            if st.button("Publish to enabled channels", type="primary", use_container_width=True):
                with st.spinner("Uploading to connected platforms..."):
                    try: st.session_state.publish_result = publish(path, plan, cfg)
                    except Exception as exc: st.error(str(exc))
            if st.session_state.publish_result:
                result = st.session_state.publish_result
                if result.get("youtube"): st.success("YouTube: " + result["youtube"])
                if result.get("facebook"): st.success("Facebook Reel ID: " + result["facebook"])
                if result.get("warning"): st.warning(result["warning"])

elif page == "Video Library":
    st.title("Video library")
    files = sorted(OUTPUT.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True) if OUTPUT.exists() else []
    st.caption(str(len(files)) + " generated video(s)")
    for path in files:
        with st.expander(path.name):
            st.video(path.read_bytes())
            st.download_button("Download MP4", path.read_bytes(), file_name=path.name, mime="video/mp4", key="download_" + path.name)
            meta = path.with_suffix(".json")
            if meta.exists():
                try: st.write(json.loads(meta.read_text(encoding="utf-8")).get("description", ""))
                except Exception: pass

else:
    st.title("Settings and connections")
    with st.form("channel_settings"):
        cfg["channel_name"] = st.text_input("Channel name", cfg["channel_name"])
        cfg["niche"] = st.text_area("Niche mix", cfg["niche"], height=110)
        cfg["audience"] = st.text_input("Target audience", cfg["audience"])
        cfg["style"] = st.text_area("Video style", cfg["style"], height=90)
        zones = ["America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles", "America/Phoenix", "America/Anchorage", "Pacific/Honolulu"]
        cfg["timezone"] = st.selectbox("US timezone", zones, index=zones.index(cfg["timezone"]) if cfg["timezone"] in zones else 0)
        try: default_time = datetime.strptime(cfg["daily_post_time"], "%H:%M").time()
        except ValueError: default_time = datetime.strptime("19:00", "%H:%M").time()
        cfg["daily_post_time"] = st.time_input("Daily publishing time", value=default_time).strftime("%H:%M")
        cfg["text_model"] = st.text_input("Text model", cfg["text_model"])
        cfg["video_model"] = st.text_input("Video model", cfg["video_model"])
        cfg["youtube_enabled"] = st.checkbox("Enable YouTube uploads", cfg["youtube_enabled"])
        cfg["facebook_enabled"] = st.checkbox("Enable Facebook Page Reels", cfg["facebook_enabled"])
        cfg["auto_publish"] = st.checkbox("Publish publicly automatically (otherwise Unlisted/Draft)", cfg["auto_publish"])
        submitted = st.form_submit_button("Save settings", type="primary")
    if submitted:
        save_config(cfg)
        st.success("Settings saved.")
    st.subheader("Credentials checklist")
    st.markdown("1. Add GEMINI_API_KEY to a local .env file.\n2. Save Google OAuth Desktop credentials beside this app as client_secret.json.\n3. Add FACEBOOK_PAGE_ID and FACEBOOK_PAGE_ACCESS_TOKEN to .env.")
    st.warning("Never commit .env, OAuth JSON, access tokens, private config, history database or generated videos to GitHub.")
    st.write("Daily automation: run python worker.py in a second terminal and keep the computer/server online.")
    st.markdown("Official guides: [Gemini API](https://ai.google.dev/gemini-api/docs) · [YouTube uploads](https://developers.google.com/youtube/v3/guides/uploading_a_video) · [Facebook Reels API](https://developers.facebook.com/docs/graph-api/reference/page/video_reels/)")

st.caption("US Shorts Studio · Review AI-generated facts, voice, visuals and platform rules before public publishing.")
