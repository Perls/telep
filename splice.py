#!/usr/bin/env python3
"""
Splice a single ElevenLabs MP3 into individual soundboard clips.

Usage:
  1. Drop the big MP3 from ElevenLabs into this folder
  2. python splice.py <filename.mp3>

It detects silence gaps between phrases and splits into audio/ folder.
"""

import os
import re
import sys
import subprocess
import glob

# Clip IDs in the exact order they appear in the combined audio
CLIP_ORDER = [
    "qf-hmm",
    "qf-goon",
    "qf-really",
    "qf-hold",
    "qf-wow",
    "qf-uhhuh",
    "qf-again",
    "qf-ohmy",
    "qf-then",
    "confused-who",
    "confused-cat",
    "confused-wendys",
    "confused-french",
    "time-pen",
    "time-spell",
    "time-phone",
    "time-start",
    "hype-everything",
    "hype-best",
    "hype-waiting",
    "hype-friends",
    "absurd-crystal",
    "absurd-tuesday",
    "absurd-plant",
    "absurd-sub",
    "power-manager",
    "power-id",
    "power-record",
    "power-writing",
]

def find_ffmpeg():
    """Find ffmpeg binary."""
    # Try PATH first
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return "ffmpeg"
    except (FileNotFoundError, subprocess.CalledProcessError):
        pass

    # Try winget install location
    winget_glob = os.path.expanduser(
        "~/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe"
    )
    matches = glob.glob(winget_glob)
    if matches:
        return matches[0]

    # Try common Windows locations
    for path in [
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
    ]:
        if os.path.exists(path):
            return path

    return None


def detect_silences(ffmpeg, input_file, silence_thresh=-35, min_silence_ms=500):
    """Use ffmpeg silencedetect to find silence regions."""
    cmd = [
        ffmpeg, "-i", input_file,
        "-af", f"silencedetect=noise={silence_thresh}dB:d={min_silence_ms / 1000}",
        "-f", "null", "-"
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    output = result.stderr  # ffmpeg outputs to stderr

    # Parse silence_start and silence_end from output
    starts = []
    ends = []
    for line in output.split("\n"):
        if "silence_start:" in line:
            m = re.search(r"silence_start:\s*([\d.]+)", line)
            if m:
                starts.append(float(m.group(1)))
        elif "silence_end:" in line:
            m = re.search(r"silence_end:\s*([\d.]+)", line)
            if m:
                ends.append(float(m.group(1)))

    return list(zip(starts, ends))


def get_duration(ffmpeg, input_file):
    """Get total duration of audio file."""
    cmd = [ffmpeg, "-i", input_file, "-f", "null", "-"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+)\.(\d+)", result.stderr)
    if m:
        h, mi, s, cs = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
        return h * 3600 + mi * 60 + s + cs / 100
    return 0


def extract_segment(ffmpeg, input_file, start, end, output_file):
    """Extract a segment from the audio file."""
    cmd = [
        ffmpeg, "-y",
        "-i", input_file,
        "-ss", f"{start:.3f}",
        "-to", f"{end:.3f}",
        "-c:a", "libmp3lame",
        "-q:a", "2",  # High quality
        output_file
    ]
    subprocess.run(cmd, capture_output=True, check=True)


def main():
    if len(sys.argv) < 2:
        # Auto-detect: look for any MP3 in current dir that isn't in audio/
        script_dir = os.path.dirname(os.path.abspath(__file__))
        mp3s = [
            f for f in os.listdir(script_dir)
            if f.lower().endswith(".mp3") and f != "splice.py"
        ]
        if len(mp3s) == 1:
            input_file = os.path.join(script_dir, mp3s[0])
            print(f"Auto-detected: {mp3s[0]}")
        elif len(mp3s) > 1:
            print("Multiple MP3s found. Specify which one:")
            for f in mp3s:
                print(f"  python splice.py \"{f}\"")
            sys.exit(1)
        else:
            print("No MP3 found. Drop your ElevenLabs MP3 into this folder and run again.")
            print("  python splice.py <filename.mp3>")
            sys.exit(1)
    else:
        input_file = sys.argv[1]
        if not os.path.isabs(input_file):
            input_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), input_file)

    if not os.path.exists(input_file):
        print(f"File not found: {input_file}")
        sys.exit(1)

    # Find ffmpeg
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        print("ffmpeg not found. Install it: winget install Gyan.FFmpeg")
        sys.exit(1)
    print(f"Using ffmpeg: {ffmpeg}")

    # Get duration
    duration = get_duration(ffmpeg, input_file)
    print(f"Audio duration: {duration:.1f}s")

    # Detect silences
    print("Detecting silence gaps...")
    silences = detect_silences(ffmpeg, input_file)
    print(f"Found {len(silences)} silence gaps")

    expected = len(CLIP_ORDER) - 1  # gaps between N clips = N-1

    if len(silences) < expected:
        print(f"\nWarning: Expected {expected} gaps for {len(CLIP_ORDER)} clips, found {len(silences)}.")
        print("Trying with shorter minimum silence...")
        silences = detect_silences(ffmpeg, input_file, silence_thresh=-35, min_silence_ms=400)
        print(f"Retry found {len(silences)} silence gaps")

    if len(silences) < expected:
        print(f"\nStill only {len(silences)} gaps. Will split what we can.")
        print("You may need to manually split the remaining clips.")

    # Calculate segment boundaries
    # Each segment runs from end of previous silence to start of next silence
    segments = []
    # First segment: 0 -> start of first silence
    if silences:
        segments.append((0, silences[0][0]))
        # Middle segments: end of silence N -> start of silence N+1
        for i in range(len(silences) - 1):
            seg_start = silences[i][1]      # end of silence i
            seg_end = silences[i + 1][0]    # start of silence i+1
            segments.append((seg_start, seg_end))
        # Last segment: end of last silence -> end of file
        segments.append((silences[-1][1], duration))

    print(f"Identified {len(segments)} audio segments")

    if len(segments) != len(CLIP_ORDER):
        print(f"\nMismatch: {len(segments)} segments vs {len(CLIP_ORDER)} expected clips.")
        if len(segments) > len(CLIP_ORDER):
            print("Extra segments detected — using first", len(CLIP_ORDER))
            segments = segments[:len(CLIP_ORDER)]
        else:
            print(f"Will export {len(segments)} clips, {len(CLIP_ORDER) - len(segments)} will be missing.")

    # Create output directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    audio_dir = os.path.join(script_dir, "audio")
    os.makedirs(audio_dir, exist_ok=True)

    # Extract segments
    print(f"\nExporting clips to {audio_dir}/")
    for i, (start, end) in enumerate(segments):
        if i >= len(CLIP_ORDER):
            break
        clip_id = CLIP_ORDER[i]
        outpath = os.path.join(audio_dir, f"{clip_id}.mp3")
        dur = end - start
        print(f"  [{i+1}/{len(segments)}] {clip_id}.mp3 ({dur:.1f}s)", end="", flush=True)
        try:
            extract_segment(ffmpeg, input_file, start, end, outpath)
            size = os.path.getsize(outpath)
            print(f" — {size:,} bytes")
        except subprocess.CalledProcessError as e:
            print(f" — ERROR: {e}")

    print(f"\nDone! {min(len(segments), len(CLIP_ORDER))} clips exported to audio/")
    print("Open index.html — clips will play automatically.")


if __name__ == "__main__":
    main()
