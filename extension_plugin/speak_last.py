#!/usr/bin/env python3
"""
Antigravity Stop Hook Handler
Receives JSON metadata via stdin from Antigravity, extracts the latest response,
and plays audio in the background without blocking the IDE.
"""

import json
import os
import subprocess
import sys

def main():
    try:
        input_data = sys.stdin.read()
        if not input_data:
            print(json.dumps({}))
            return

        payload = json.loads(input_data)
        transcript_path = payload.get("transcriptPath")
        if not transcript_path or not os.path.exists(transcript_path):
            print(json.dumps({}))
            return

        # Find the last MODEL PLANNER_RESPONSE in transcript
        last_content = None
        with open(transcript_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    if (
                        data.get("source") == "MODEL"
                        and data.get("type") == "PLANNER_RESPONSE"
                        and data.get("status") == "DONE"
                        and data.get("content")
                    ):
                        last_content = data.get("content")
                except Exception:
                    pass

        if last_content:
            # Delegate to our main background speaker
            project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            venv_python = os.path.join(project_dir, ".venv", "bin", "python3")
            if not os.path.exists(venv_python):
                venv_python = "python3"

            # Run speaker script in detached process
            speaker_script = os.path.join(project_dir, "core", "cli_speak.py")
            if os.path.exists(speaker_script):
                subprocess.Popen(
                    [venv_python, speaker_script, last_content],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True
                )
    except Exception as e:
        sys.stderr.write(f"Error in speak_last: {e}\n")

    # Antigravity Stop contract expects an empty JSON or decision
    print(json.dumps({}))

if __name__ == "__main__":
    main()
