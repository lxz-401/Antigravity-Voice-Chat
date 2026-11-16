# Voice Injector Freeze Fix Implementation Plan

**Goal:** Keep Antigravity sessions responsive while preserving voice controls.
**Spec:** User reports freezes began after installing this project's voice integration.
**Architecture:** Make DOM injection idempotent, debounce observer callbacks, and retain one controller/socket per document. Bound CDP requests and target only the Antigravity UI.
**Tech Stack:** Python asyncio, CDP, browser JavaScript.

## Constraints and review focus

Preserve message history, speech controls, user settings, and unrelated edits. Check repeated injection, added/replaced message controls, playback status updates, reconnect cleanup, and missing/unresponsive CDP targets.

## Tasks

- [x] Add real Chromium regression tests that detect observer starvation and duplicate sockets.
- [x] Fix `core/ui_injector.py` without changing speech behavior.
- [x] Run regression tests, restore diagnostic-only settings, restart the companion and Antigravity, and verify sessions respond.
- [x] Review the diff and commit the focused fix.

## Verification

Real Chromium regression tests pass. The old code fails with an event-loop timeout and opens four sockets after repeated injection. Both the 489-step and 2324-step Antigravity sessions load with the fixed companion active; diagnostic-only settings were restored.
