"""One-time Gmail OAuth: prints a refresh token for .env.

1. In Google Cloud, enable the Gmail API and create an OAuth client of type
   "Desktop app". Download it as credentials.json into the project root.
2. Run: uv run python scripts/get_refresh_token.py
3. Sign in with the support inbox account and copy the printed values to .env.
"""

import json

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]

flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
client = json.load(open("credentials.json"))["installed"]
print(f"GOOGLE_CLIENT_ID={client['client_id']}")
print(f"GOOGLE_CLIENT_SECRET={client['client_secret']}")
print(f"GOOGLE_REFRESH_TOKEN={creds.refresh_token}")
