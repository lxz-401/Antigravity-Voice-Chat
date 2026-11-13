"""
UI Injector for Antigravity Desktop.
Injects a native speaker button next to the 'Copy' and 'Thumbs' buttons
and a floating STOP button in Antigravity's chat interface via Chrome DevTools Protocol (CDP).
"""

import asyncio
import json
import os
import aiohttp
import websockets


def get_devtools_info():
    port_file = os.path.expanduser("~/.config/Antigravity/DevToolsActivePort")
    if not os.path.exists(port_file):
        return None, None
    try:
        with open(port_file, "r") as f:
            lines = [line.strip() for line in f if line.strip()]
            if lines:
                port = int(lines[0])
                path = lines[1] if len(lines) > 1 else ""
                return port, path
    except Exception:
        pass
    return None, None


INJECTION_JS = r"""
(() => {
    // Disconnect previous observer if any
    if (window.__agy_voice_observer) {
        window.__agy_voice_observer.disconnect();
    }

    const SPEAKER_ICON = `
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 -960 960 960" fill="currentColor" class="h-4 w-4">
            <path d="M560-131v-82q90-26 145-100t55-167q0-93-55-167T560-747v-82q124 28 202 125.5T840-480q0 126-78 223.5T560-131ZM120-360v-240h160l200-200v640L280-360H120Zm440 40v-320q46 17 73 56.5t27 83.5q0 44-27 83.5T560-320Z"/>
        </svg>
    `;

    const STOP_ICON = `
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 -960 960 960" fill="currentColor" class="h-4 w-4">
            <rect x="240" y="-720" width="480" height="480" rx="80"/>
        </svg>
    `;

    let isSpeaking = false;
    let currentSpeakingBtn = null;

    // Manage Floating Stop Pill
    function updateFloatingStopPill(speaking) {
        let pill = document.getElementById('agy-floating-stop-pill');
        if (speaking) {
            if (!pill) {
                pill = document.createElement('div');
                pill.id = 'agy-floating-stop-pill';
                pill.style.cssText = `
                    position: fixed;
                    bottom: 90px;
                    right: 32px;
                    z-index: 999999;
                    display: flex;
                    align-items: center;
                    gap: 8px;
                    padding: 8px 16px;
                    background: #181b22;
                    border: 1px solid rgba(239, 68, 68, 0.6);
                    border-radius: 20px;
                    color: #fca5a5;
                    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.6), 0 0 10px rgba(239, 68, 68, 0.25);
                    font-family: inherit;
                    font-size: 12px;
                    font-weight: 600;
                    cursor: pointer;
                    user-select: none;
                    transition: transform 0.15s ease, background 0.15s ease;
                `;
                pill.innerHTML = `
                    <span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:#ef4444;box-shadow:0 0 6px #ef4444;"></span>
                    ${STOP_ICON}
                    <span>Ovozni to'xtatish</span>
                `;
                pill.onmouseenter = () => { pill.style.background = '#281c20'; pill.style.transform = 'scale(1.04)'; };
                pill.onmouseleave = () => { pill.style.background = '#181b22'; pill.style.transform = 'scale(1)'; };
                pill.onclick = (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    stopSpeech();
                };
                document.body.appendChild(pill);
            }
            pill.style.display = 'flex';
        } else {
            if (pill) {
                pill.style.display = 'none';
            }
        }
    }

    async function stopSpeech() {
        try {
            await fetch('http://127.0.0.1:8765/api/stop', {
                method: 'POST',
                mode: 'cors'
            });
        } catch (err) {
            console.error('[Voice TTS] Stop error:', err);
        }
        setPlaybackState(false);
    }

    function setPlaybackState(speaking, activeBtn = null) {
        isSpeaking = speaking;
        updateFloatingStopPill(speaking);

        if (!speaking) {
            // Restore all buttons to idle speaker icon
            document.querySelectorAll('.agy-voice-btn').forEach(btn => {
                btn.innerHTML = SPEAKER_ICON;
                btn.style.color = '';
                btn.setAttribute('title', "Ovozda o'qish (TTS)");
                btn.setAttribute('aria-label', 'Speak message');
            });
            currentSpeakingBtn = null;
        } else if (activeBtn) {
            currentSpeakingBtn = activeBtn;
            activeBtn.innerHTML = STOP_ICON;
            activeBtn.style.color = '#ef4444'; // Red active stop color
            activeBtn.setAttribute('title', "To'xtatish (Stop)");
            activeBtn.setAttribute('aria-label', 'Stop speech');
        }
    }

    // Connect to WebSocket to keep in sync with audio engine status
    function initWS() {
        try {
            const ws = new WebSocket('ws://127.0.0.1:8765/ws');
            ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    if (data.type === 'status') {
                        if (data.state === 'speaking') {
                            setPlaybackState(true, currentSpeakingBtn);
                        } else if (data.state === 'idle') {
                            setPlaybackState(false);
                        }
                    }
                } catch (e) {}
            };
            ws.onclose = () => setTimeout(initWS, 3000);
        } catch (e) {
            setTimeout(initWS, 3000);
        }
    }
    initWS();

    function injectVoiceButtons() {
        const copyButtons = document.querySelectorAll('button[aria-label="Copy"].agy-button');
        copyButtons.forEach(copyBtn => {
            const parent = copyBtn.parentElement;
            if (!parent) return;

            let voiceBtn = parent.querySelector('.agy-voice-btn');
            if (voiceBtn) return; // already present

            voiceBtn = document.createElement('button');
            voiceBtn.type = 'button';
            voiceBtn.className = copyBtn.className + ' agy-voice-btn';
            voiceBtn.setAttribute('aria-label', 'Speak message');
            voiceBtn.setAttribute('title', "Ovozda o'qish (TTS)");
            voiceBtn.style.marginRight = '2px';
            voiceBtn.innerHTML = SPEAKER_ICON;

            voiceBtn.addEventListener('click', async (e) => {
                e.preventDefault();
                e.stopPropagation();
                e.stopImmediatePropagation();

                // If currently speaking, this button acts as STOP!
                if (isSpeaking && currentSpeakingBtn === voiceBtn) {
                    await stopSpeech();
                    return;
                }

                // If something else was speaking, stop it first
                if (isSpeaking) {
                    await stopSpeech();
                }

                // Get container text
                const container = voiceBtn.closest('.scroll-mt-4');
                let text = "";
                if (container && container.children.length >= 2) {
                    text = container.children[1].innerText || "";
                } else if (container) {
                    text = container.innerText || "";
                }

                text = text.replace(/^Agent said\s*/i, '').replace(/^Worked for[^\n]*\n+/i, '').trim();

                setPlaybackState(true, voiceBtn);

                try {
                    await fetch('http://127.0.0.1:8765/api/speak', {
                        method: 'POST',
                        mode: 'cors',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ text })
                    });
                } catch (err) {
                    console.error('[Voice TTS] Error sending speech request:', err);
                    setPlaybackState(false);
                }
            }, true);

            parent.insertBefore(voiceBtn, copyBtn);
        });
    }

    injectVoiceButtons();

    const observer = new MutationObserver(() => {
        injectVoiceButtons();
    });

    observer.observe(document.body, { childList: true, subtree: true });
    window.__agy_voice_observer = observer;
    return "Injected with Stop feature successfully";
})()
"""


async def get_main_page_ws_url(port: int) -> str | None:
    url = f"http://127.0.0.1:{port}/json/list"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=3) as resp:
                if resp.status == 200:
                    targets = await resp.json()
                    for target in targets:
                        if target.get("type") == "page" and "Antigravity" in target.get("title", ""):
                            return target.get("webSocketDebuggerUrl")
                    for target in targets:
                        if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
                            return target.get("webSocketDebuggerUrl")
    except Exception:
        pass
    return None


async def inject_into_antigravity():
    port, _ = get_devtools_info()
    if not port:
        return False

    ws_url = await get_main_page_ws_url(port)
    if not ws_url:
        return False

    try:
        async with websockets.connect(ws_url) as ws:
            payload = {
                "id": 101,
                "method": "Runtime.evaluate",
                "params": {
                    "expression": INJECTION_JS,
                    "returnByValue": True
                }
            }
            await ws.send(json.dumps(payload))
            res = await ws.recv()
            data = json.loads(res)
            return True
    except Exception:
        return False


async def run_injector_daemon():
    """Continuously ensures the buttons remain injected across window reloads."""
    while True:
        try:
            await inject_into_antigravity()
        except Exception:
            pass
        await asyncio.sleep(10)


if __name__ == "__main__":
    asyncio.run(inject_into_antigravity())
