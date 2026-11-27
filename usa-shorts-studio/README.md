US Shorts Studio

A local-first Streamlit app configured for one faceless AI short per day for a United States audience.

DEFAULT CHANNEL SETTINGS
- Audience: USA, American English
- Niche mix: AI and technology, business and entrepreneurship, science, innovation, amazing facts, consumer know-how and useful lifestyle ideas
- Style: faceless cinematic AI video with narration
- Frequency: one video per day
- Schedule: 7:00 PM America/New_York by default (editable in Settings)
- Public auto-publishing: OFF; YouTube uploads Unlisted and Facebook Reels Draft until enabled
- Video: vertical 9:16, requested 10 seconds (model output is subject to API behavior)

FEATURES
1. Generate a fresh topic, script, title, description and hashtags with Gemini.
2. Generate a vertical video with Gemini Omni 1.1 Flash.
3. Preview and download the MP4.
4. Upload to YouTube and a Facebook Page after credentials are connected.
5. Store local history and run a daily scheduler worker.

This app calls Google's Gemini API; it does not automate clicks inside Google Flow. One Omni video generation supports 3–10 seconds. The default request asks for 10 seconds; availability and output are controlled by Google's API. Check current API access and pricing before use.

WINDOWS INSTALL
1. Install Python 3.11 or newer.
2. Copy .env.example to .env and add your Gemini API key.
3. In Command Prompt, run: python -m venv .venv
4. Activate: .venv\\Scripts\\activate
5. Install: pip install -r requirements.txt
6. Start dashboard: streamlit run app.py

GEMINI
Default text model: gemini-3.6-flash. Default video model: gemini-omni-1.1-flash. Video generation requires paid-tier API access. Check current model availability, terms and costs in Google's Gemini API documentation.

YOUTUBE
Enable YouTube Data API v3 in Google Cloud. Create an OAuth 2.0 Desktop client, download its JSON, and save it in this directory as client_secret.json. The first upload opens a browser so you can authorize the channel.

FACEBOOK
A Facebook Page is required, not a personal profile or group. Configure a Meta developer app, obtain a Page access token with the necessary publishing permissions, then set FACEBOOK_PAGE_ID and FACEBOOK_PAGE_ACCESS_TOKEN in .env. Meta review or advanced access may be required.

DAILY AUTOMATION
Run streamlit run app.py in one terminal and python worker.py in another. The computer/server must remain online. For cloud hosting, run worker.py as a persistent service and store credentials in the host's secret manager. Default Graph API version is v27.0.

SECURITY AND REVIEW
Never commit .env, client_secret.json, OAuth tokens, databases, generated MP4s or private config. Public publishing is disabled by default. Review facts, voice, visuals, content rights and platform rules before enabling public publishing.
