#!/usr/bin/env python3
"""Generate ElevenLabs voice clips for Defense Station soundboard.

Usage:
  Set ELEVENLABS_API_KEY env var, or enter it when prompted.
  python generate_clips.py
"""

import os
import sys
import json
import urllib.request
import urllib.error

API_BASE = "https://api.elevenlabs.io/v1"

# All soundboard clips — clip ID -> spoken text
CLIPS = {
    # Quick fire
    "qf-hmm":       "Hmm?",
    "qf-goon":      "Go on...",
    "qf-really":    "Really?",
    "qf-hold":      "Hold on",
    "qf-wow":       "Wow!",
    "qf-uhhuh":     "Uh huh",
    "qf-again":     "Say again?",
    "qf-ohmy":      "Oh my",
    "qf-then":      "And then?",

    # Confused
    "confused-who":    "Wait, who is this? I didn't call anyone.",
    "confused-cat":    "Is this about my cat? Is my cat okay?",
    "confused-wendys": "I'm sorry, I think you have the wrong number. This is a Wendy's.",
    "confused-french": "Excusez-moi, je ne parle pas anglais. Je ne comprends rien du tout.",

    # Time Wasters
    "time-pen":    "Oh hold on, let me find a pen. Where did I put it... hold on... I know it's here somewhere...",
    "time-spell":  "Could you spell that out for me? Very slowly please. One letter at a time.",
    "time-phone":  "Oh wait, my other phone is ringing. Can you hold on a moment? Don't hang up!",
    "time-start":  "I'm sorry, could you start over from the very beginning? I wasn't really listening.",

    # Enthusiastic
    "hype-everything": "Oh my gosh, YES! Tell me absolutely everything! I have all day!",
    "hype-best":       "This is honestly the best phone call I have ever received in my entire life.",
    "hype-waiting":    "I have been waiting SO long for someone to call me about this! You have no idea!",
    "hype-friends":    "Can I tell all my friends about this? They are going to be SO jealous!",

    # Absurd
    "absurd-crystal":  "Hmm, interesting. Let me consult my crystal ball about this. One moment please.",
    "absurd-tuesday":  "Oh I'm sorry, I only make important decisions on Tuesdays. Could you call back then?",
    "absurd-plant":    "Hold on, let me check with my houseplant. He handles all my major decisions.",
    "absurd-sub":      "I can barely hear you. I'm currently in a submarine. The reception down here is terrible.",

    # Power Moves
    "power-manager": "Actually, I would like to speak to YOUR manager please.",
    "power-id":      "Can I get your full name and employee ID number please? I'm writing this down.",
    "power-record":  "Just so you know, this phone call is being recorded for quality assurance purposes.",
    "power-writing": "Could you please send me all of that information in writing? I'll need it for my records.",
}


def api_get(path, api_key):
    req = urllib.request.Request(
        f"{API_BASE}{path}",
        headers={"xi-api-key": api_key}
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def generate_clip(voice_id, text, api_key, model="eleven_multilingual_v2"):
    data = json.dumps({
        "text": text,
        "model_id": model,
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75
        }
    }).encode()

    req = urllib.request.Request(
        f"{API_BASE}/text-to-speech/{voice_id}",
        data=data,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg"
        }
    )

    with urllib.request.urlopen(req) as resp:
        return resp.read()


def main():
    api_key = os.environ.get("ELEVENLABS_API_KEY", "")
    if not api_key:
        api_key = input("Enter your ElevenLabs API key: ").strip()

    if not api_key:
        print("No API key provided. Exiting.")
        sys.exit(1)

    # List available voices
    print("\nFetching available voices...")
    try:
        data = api_get("/voices", api_key)
    except urllib.error.HTTPError as e:
        print(f"Error fetching voices: {e.code} — check your API key")
        sys.exit(1)

    voices = data["voices"]
    print(f"\nAvailable voices ({len(voices)}):")
    for i, v in enumerate(voices):
        labels = v.get("labels", {})
        accent = labels.get("accent", "")
        gender = labels.get("gender", "")
        desc = f" — {gender}, {accent}" if gender or accent else ""
        print(f"  {i + 1}. {v['name']}{desc}")

    choice = input("\nPick a voice number: ").strip()
    try:
        idx = int(choice) - 1
        voice = voices[idx]
    except (ValueError, IndexError):
        print("Invalid choice. Exiting.")
        sys.exit(1)

    voice_id = voice["voice_id"]
    print(f"\nUsing voice: {voice['name']} ({voice_id})")

    # Create audio directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    audio_dir = os.path.join(script_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)

    # Generate clips
    total = len(CLIPS)
    generated = 0
    skipped = 0
    errors = 0

    for i, (clip_id, text) in enumerate(CLIPS.items(), 1):
        outpath = os.path.join(audio_dir, f"{clip_id}.mp3")

        if os.path.exists(outpath):
            print(f"  [{i}/{total}] {clip_id} — already exists, skipping")
            skipped += 1
            continue

        print(f"  [{i}/{total}] {clip_id} — generating...", end="", flush=True)
        try:
            audio_data = generate_clip(voice_id, text, api_key)
            with open(outpath, "wb") as f:
                f.write(audio_data)
            print(f" done ({len(audio_data):,} bytes)")
            generated += 1
        except urllib.error.HTTPError as e:
            body = e.read().decode()
            print(f" ERROR {e.code}: {body}")
            errors += 1

    print(f"\nDone! Generated: {generated}, Skipped: {skipped}, Errors: {errors}")
    print(f"Audio clips saved to: {audio_dir}")
    print("Open index.html on your phone — clips will play automatically.")


if __name__ == "__main__":
    main()
