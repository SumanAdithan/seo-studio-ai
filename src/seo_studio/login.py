"""Sign in to Google once in the browser. Saves a read-only token in secrets/google-token.json.
Run it again if the tool says the sign-in expired:  seo-studio login"""
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

from seo_studio.google import CLIENT_FILE, SCOPES, TOKEN_FILE

if not CLIENT_FILE.exists():
    sys.exit(f"Missing {CLIENT_FILE}. Download the Desktop-app login file from Google Cloud and save it there (README, Set up).")

flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_FILE), SCOPES)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline",
                              authorization_prompt_message="A browser window opens. Sign in with the Google account "
                              "that can see Search Console and GA4.\nIf it doesn't open, use this link: {url}\n",
                              success_message="Signed in. You can close this tab and go back to the terminal.")
TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
print(f"Saved {TOKEN_FILE}. SEO Studio can now read Search Console and GA4 (read-only).")
