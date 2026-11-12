"""
Transcript Watcher for Antigravity Voice Chat.
Monitors Antigravity conversation transcripts in real-time and extracts AI responses.
"""

import asyncio
import glob
import json
import os
from typing import Callable, Optional, Set


class TranscriptWatcher:
    def __init__(self, antigravity_data_dir: Optional[str] = None):
        if not antigravity_data_dir:
            antigravity_data_dir = os.path.expanduser("~/.gemini/antigravity")
        self.data_dir = antigravity_data_dir
        self.brain_dir = os.path.join(self.data_dir, "brain")
        self.active_file: Optional[str] = None
        self.last_pos: int = 0
        self.last_step_index: int = -1
        self.seen_responses: Set[str] = set()
        self.is_running = False
        self.on_new_response: Optional[Callable[[str, dict], None]] = None

    def find_latest_transcript(self) -> Optional[str]:
        """Finds the most recently modified transcript.jsonl file."""
        pattern = os.path.join(self.brain_dir, "*", ".system_generated", "logs", "transcript.jsonl")
        files = glob.glob(pattern)
        if not files:
            return None
        # Sort by modification time descending
        files.sort(key=lambda f: os.path.getmtime(f), reverse=True)
        return files[0]

    def _sync_to_end(self, filepath: str):
        """Sets cursor to the end of the file so only new incoming responses are spoken."""
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        step_idx = data.get("step_index", -1)
                        if step_idx > self.last_step_index:
                            self.last_step_index = step_idx
                        content = data.get("content")
                        if content and data.get("source") == "MODEL":
                            self.seen_responses.add(content[:100])
                    except Exception:
                        pass
                self.last_pos = f.tell()
        except Exception as e:
            print(f"[Watcher] Error syncing to end of file: {e}")

    async def start(self):
        """Starts monitoring the transcript file."""
        self.is_running = True
        print("[Watcher] Started Antigravity transcript watcher...")

        while self.is_running:
            latest = self.find_latest_transcript()
            if latest and latest != self.active_file:
                print(f"[Watcher] Switched to active transcript: {latest}")
                self.active_file = latest
                self.last_pos = 0
                self.last_step_index = -1
                self._sync_to_end(latest)

            if self.active_file and os.path.exists(self.active_file):
                try:
                    current_size = os.path.getsize(self.active_file)
                    if current_size > self.last_pos:
                        with open(self.active_file, "r", encoding="utf-8") as f:
                            f.seek(self.last_pos)
                            for line in f:
                                line = line.strip()
                                if not line:
                                    continue
                                try:
                                    entry = json.loads(line)
                                    step_idx = entry.get("step_index", -1)
                                    source = entry.get("source")
                                    entry_type = entry.get("type")
                                    status = entry.get("status")
                                    content = entry.get("content", "")

                                    # Check for Model Response
                                    if (
                                        source == "MODEL"
                                        and entry_type == "PLANNER_RESPONSE"
                                        and status == "DONE"
                                        and content
                                        and step_idx > self.last_step_index
                                    ):
                                        self.last_step_index = step_idx
                                        snippet = content[:100]
                                        if snippet not in self.seen_responses:
                                            self.seen_responses.add(snippet)
                                            if self.on_new_response:
                                                # Call listener in asyncio task
                                                asyncio.create_task(
                                                    self._dispatch_response(content, entry)
                                                )
                                except json.JSONDecodeError:
                                    pass
                            self.last_pos = f.tell()
                except Exception as e:
                    print(f"[Watcher] Read error: {e}")

            await asyncio.sleep(0.5)

    async def _dispatch_response(self, content: str, raw_entry: dict):
        if self.on_new_response:
            try:
                res = self.on_new_response(content, raw_entry)
                if asyncio.iscoroutine(res):
                    await res
            except Exception as e:
                print(f"[Watcher] Callback error: {e}")

    def stop(self):
        self.is_running = False
