from datetime import datetime, timezone
import os
import requests

CLIENT_ID = os.environ.get("TWITCH_CLIENT_ID")
CLIENT_SECRET = os.environ.get("TWITCH_CLIENT_SECRET")
WEBHOOK_URL = os.environ.get("WEBHOOK_URL")
MINER_DISPATCH_TOKEN = os.environ.get("MINER_DISPATCH_TOKEN")

MINER_REPO = "ajaxjones610-droid/bajiru-minrs"
MINER_WORKFLOW = "bajiru.yml"

# List of streamers to track (13 total)
STREAMERS = [
    "bajiru_en",
    "novaaokami",
    "gmhikaru",
    "ludwig",
    "timthetatman",
    "gothamchess",
    "vei",
    "sodapoppin",
    "summit1g",
    "vulpeshd",
    "disguisedtoast",
    "baycon_",
    "stevesuptic",
    "supertf",
    "pge4",
    "sugarfree",
    "jojothamofo",
    "feinberg",
    "iitztimmy"
]

STATE_FILE = "live_state.txt"


def get_app_token():
  res = requests.post(
      "https://id.twitch.tv/oauth2/token",
      data={
          "client_id": CLIENT_ID,
          "client_secret": CLIENT_SECRET,
          "grant_type": "client_credentials",
      },
  ).json()
  return res.get("access_token")


def calculate_uptime(started_at_str):
  """Calculates stream uptime from Twitch's started_at ISO timestamp."""
  if not started_at_str:
    return "Just started"
  try:
    start_time = datetime.fromisoformat(
        started_at_str.replace("Z", "+00:00")
    )
    now = datetime.now(timezone.utc)
    duration = now - start_time

    total_seconds = int(duration.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60

    if hours > 0:
      return f"{hours}h {minutes}m"
    return f"{minutes}m"
  except Exception:
    return "Just started"


def trigger_miner(streamer_name, seconds):
  """Triggers the GitHub Actions workflow for a specific streamer and duration."""
  if not MINER_DISPATCH_TOKEN:
    print("Warning: MINER_DISPATCH_TOKEN not set; skipping miner trigger.")
    return

  url = f"https://api.github.com/repos/{MINER_REPO}/actions/workflows/{MINER_WORKFLOW}/dispatches"
  headers = {
      "Accept": "application/vnd.github+json",
      "Authorization": f"Bearer {MINER_DISPATCH_TOKEN}",
      "X-GitHub-Api-Version": "2022-11-28",
  }
  body = {
      "ref": "main",
      "inputs": {
          "streamer": streamer_name.lower(),
          "seconds": str(seconds),
      },
  }
  res = requests.post(url, headers=headers, json=body)
  if res.status_code == 204:
    print(f"Triggered miner for {streamer_name} ({seconds}s).")
  else:
    print(
        f"Failed to trigger miner for {streamer_name} ({res.status_code}):"
        f" {res.text}"
    )


def main():
  if not CLIENT_ID or not CLIENT_SECRET or not WEBHOOK_URL:
    print("Error: Missing environment variables.")
    return

  token = get_app_token()
  headers = {"Client-ID": CLIENT_ID, "Authorization": f"Bearer {token}"}

  params = [("user_login", s) for s in STREAMERS]

  response = requests.get(
      "https://api.twitch.tv/helix/streams", headers=headers, params=params
  )
  if response.status_code != 200:
    print(f"Failed to fetch streams: {response.text}")
    return

  live_data = response.json().get("data", [])
  current_live = {stream["user_name"].lower() for stream in live_data}

  # Load previous live state
  previously_live = set()
  if os.path.exists(STATE_FILE):
    with open(STATE_FILE, "r") as f:
      previously_live = set(
          line.strip().lower() for line in f if line.strip()
      )

  newly_live = current_live - previously_live

  for stream in live_data:
    name = stream["user_name"]
    if name.lower() in newly_live:
      title = stream.get("title", "No Title")
      game = stream.get("game_name", "Unknown Category")
      started_at = stream.get("started_at", "")
      uptime = calculate_uptime(started_at)
      stream_url = f"https://twitch.tv/{name}"

      thumbnail_template = stream.get("thumbnail_url", "")
      image_url = thumbnail_template.replace("{width}", "1280").replace(
          "{height}", "720"
      )

      payload = {
          "content": f"🔴 **{name}** is live on Twitch!",
          "embeds": [{
              "title": title,
              "url": stream_url,
              "color": 9520895,  # Twitch Purple
              "author": {"name": f"{name} is now LIVE!"},
              "fields": [
                  {"name": "Playing", "value": game, "inline": True},
                  {"name": "Uptime", "value": uptime, "inline": True},
              ],
              "image": {"url": image_url},
          }],
      }

      requests.post(WEBHOOK_URL, json=payload)
      print(
          f"Notification sent for {name} (Uptime: {uptime}) with thumbnail"
      )

      if name.lower() == "bajiru_en":
        trigger_miner("bajiru_en", 18000)  # 5 hours
      else:
        trigger_miner(name.lower(), 900)  # 15 mins (ensures 10-min watch streak registers)

  # Save current live state
  with open(STATE_FILE, "w") as f:
    for name in current_live:
      f.write(f"{name}\n")


if __name__ == "__main__":
  main()
