"""
UI Injector for Antigravity Desktop.
Injects native speaker, pause, resume, and stop controls in Antigravity's chat interface
via Chrome DevTools Protocol (CDP).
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
    const VERSION = 4;
    if (window.__agy_voice_controller?.version === VERSION) {
        return "Voice controls already installed";
    }
    window.__agy_voice_controller?.dispose();
    if (window.__agy_voice_observer) {
        window.__agy_voice_observer.disconnect();
    }

    const SPEAKER_ICON = `
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 -960 960 960" fill="currentColor" class="h-4 w-4">
            <path d="M560-131v-82q90-26 145-100t55-167q0-93-55-167T560-747v-82q124 28 202 125.5T840-480q0 126-78 223.5T560-131ZM120-360v-240h160l200-200v640L280-360H120Zm440 40v-320q46 17 73 56.5t27 83.5q0 44-27 83.5T560-320Z"/>
        </svg>
    `;

    const PAUSE_ICON = `
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 -960 960 960" fill="currentColor" class="h-4 w-4">
            <path d="M520-200v-560h240v560H520Zm-320 0v-560h240v560H200Z"/>
        </svg>
    `;

    const RESUME_ICON = `
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 -960 960 960" fill="currentColor" class="h-4 w-4">
            <path d="M320-200v-560l440 280-440 280Z"/>
        </svg>
    `;

    const STOP_ICON = `
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 -960 960 960" fill="currentColor" class="h-4 w-4">
            <rect x="240" y="-720" width="480" height="480" rx="80"/>
        </svg>
    `;

    let disposed = false;
    let socket = null;
    let reconnectTimer = null;
    let injectionTimer = null;
    let currentState = null; // "speaking", "paused", "idle"
    let currentSpeakingBtn = null;

    // Create or update the floating control widget
    function updateFloatingPill(state) {
        let pill = document.getElementById('agy-floating-control-pill');
        if (state === "speaking" || state === "paused") {
            if (!pill) {
                pill = document.createElement('div');
                pill.id = 'agy-floating-control-pill';
                pill.style.cssText = `
                    position: fixed;
                    bottom: 90px;
                    right: 32px;
                    z-index: 999999;
                    display: flex;
                    align-items: center;
                    gap: 6px;
                    padding: 6px 12px;
                    background: #181b22;
                    border: 1px solid rgba(139, 92, 246, 0.4);
                    border-radius: 24px;
                    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.6), 0 0 10px rgba(139, 92, 246, 0.2);
                    font-family: inherit;
                    user-select: none;
                `;

                // Pause / Resume Button
                const btnPause = document.createElement('button');
                btnPause.id = 'agy-pill-pause-btn';
                btnPause.type = 'button';
                btnPause.style.cssText = `
                    display: flex;
                    align-items: center;
                    gap: 5px;
                    background: rgba(139, 92, 246, 0.2);
                    border: 1px solid rgba(139, 92, 246, 0.5);
                    border-radius: 16px;
                    color: #c4b5fd;
                    padding: 4px 10px;
                    font-size: 12px;
                    font-weight: 600;
                    cursor: pointer;
                    transition: all 0.15s ease;
                `;
                btnPause.onclick = async (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    await fetch('http://127.0.0.1:8765/api/toggle-pause', { method: 'POST', mode: 'cors' });
                };

                // Stop Button
                const btnStop = document.createElement('button');
                btnStop.id = 'agy-pill-stop-btn';
                btnStop.type = 'button';
                btnStop.style.cssText = `
                    display: flex;
                    align-items: center;
                    gap: 5px;
                    background: rgba(239, 68, 68, 0.15);
                    border: 1px solid rgba(239, 68, 68, 0.4);
                    border-radius: 16px;
                    color: #fca5a5;
                    padding: 4px 10px;
                    font-size: 12px;
                    font-weight: 600;
                    cursor: pointer;
                    transition: all 0.15s ease;
                `;
                btnStop.innerHTML = `${STOP_ICON} <span>To'xtatish</span>`;
                btnStop.onclick = async (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    await fetch('http://127.0.0.1:8765/api/stop', { method: 'POST', mode: 'cors' });
                };

                pill.appendChild(btnPause);
                pill.appendChild(btnStop);
                document.body.appendChild(pill);
            }

            const btnPause = document.getElementById('agy-pill-pause-btn');
            if (btnPause) {
                if (state === "speaking") {
                    btnPause.innerHTML = `${PAUSE_ICON} <span>Pauza</span>`;
                    btnPause.style.color = '#c4b5fd';
                    btnPause.style.background = 'rgba(139, 92, 246, 0.2)';
                } else {
                    btnPause.innerHTML = `${RESUME_ICON} <span>Davom ettirish</span>`;
                    btnPause.style.color = '#fef08a';
                    btnPause.style.background = 'rgba(234, 179, 8, 0.2)';
                }
            }
            pill.style.display = 'flex';
        } else {
            if (pill) {
                pill.style.display = 'none';
            }
        }
    }

    function setPlaybackState(state, activeBtn = null) {
        if (disposed || (state === currentState && (!activeBtn || activeBtn === currentSpeakingBtn))) return;
        currentState = state;
        updateFloatingPill(state);

        if (state === "idle") {
            document.querySelectorAll('.agy-voice-btn').forEach(btn => {
                btn.innerHTML = SPEAKER_ICON;
                btn.style.color = '';
                btn.setAttribute('title', "Ovozda o'qish (TTS)");
            });
            currentSpeakingBtn = null;
        } else if (state === "speaking") {
            const btn = activeBtn || currentSpeakingBtn;
            if (btn) {
                currentSpeakingBtn = btn;
                btn.innerHTML = PAUSE_ICON;
                btn.style.color = '#8b5cf6'; // Violet active pause
                btn.setAttribute('title', "Pauza qilish");
            }
        } else if (state === "paused") {
            const btn = activeBtn || currentSpeakingBtn;
            if (btn) {
                currentSpeakingBtn = btn;
                btn.innerHTML = RESUME_ICON;
                btn.style.color = '#eab308'; // Amber resume
                btn.setAttribute('title', "Davom ettirish");
            }
        }
    }

    // Connect to WebSocket to keep in sync with audio engine status
    function scheduleReconnect() {
        if (!disposed) reconnectTimer = setTimeout(initWS, 3000);
    }

    function initWS() {
        if (disposed) return;
        try {
            const ws = new WebSocket('ws://127.0.0.1:8765/ws');
            socket = ws;
            ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    if (data.type === 'status') {
                        setPlaybackState(data.state);
                    }
                } catch (e) {}
            };
            ws.onclose = scheduleReconnect;
        } catch (e) {
            scheduleReconnect();
        }
    }
    initWS();

    function injectVoiceButtons() {
        const copyButtons = document.querySelectorAll('button[aria-label="Copy"].agy-button');
        copyButtons.forEach(copyBtn => {
            const parent = copyBtn.parentElement;
            if (!parent) return;

            const oldVoiceBtn = parent.querySelector('.agy-voice-btn');
            if (oldVoiceBtn) return;

            const voiceBtn = document.createElement('button');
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

                // If currently speaking or paused for THIS button, toggle pause/resume!
                if (currentSpeakingBtn === voiceBtn) {
                    if (currentState === "speaking") {
                        await fetch('http://127.0.0.1:8765/api/pause', { method: 'POST', mode: 'cors' });
                        return;
                    } else if (currentState === "paused") {
                        await fetch('http://127.0.0.1:8765/api/resume', { method: 'POST', mode: 'cors' });
                        return;
                    }
                }

                // If another message was playing, stop it first
                if (currentState !== "idle") {
                    await fetch('http://127.0.0.1:8765/api/stop', { method: 'POST', mode: 'cors' });
                }

                // Get container text cleanly without code, styling, or UI artifacts
                const container = voiceBtn.closest('.scroll-mt-4');
                const mdRoot = container ? container.querySelector('[data-markdown-root]') : null;
                let targetElem = mdRoot || ((container && container.children.length >= 2) ? container.children[1] : container);
                let text = "";
                if (targetElem) {
                    const clone = targetElem.cloneNode(true);
                    // Completely remove style, script, fenced code blocks (<pre>), svgs, buttons, sr-only headers, and tool widgets (preserve inline <code>)
                    clone.querySelectorAll('style, script, pre, [data-testid*="code-block"], .code-block, [class*="code-block"], svg, button, .sr-only, [aria-hidden="true"]').forEach(el => el.remove());
                    text = clone.innerText || "";
                }

                // Clean CSS comments, headers, and UI metrics
                text = text.replace(/\/\*[\s\S]*?\*\//g, '');
                text = text.replace(/^(Agent|You)\s+said\b[^\n]*\n*/gim, '');
                text = text.replace(/^(Worked|Thought)\s+for\s+[^\n]*\n*/gim, '');
                text = text.replace(/^\d+\s+(seconds?|minutes?|hours?|days?|[smhd])\s+ago[^\n]*\n*/gim, '');
                text = text.replace(/^\d+\s+files?\s+changed[^\n]*\n*/gim, '');
                text = text.replace(/^\s*Review\s*$/gim, '');
                text = text.trim();

                setPlaybackState("speaking", voiceBtn);

                try {
                    await fetch('http://127.0.0.1:8765/api/speak', {
                        method: 'POST',
                        mode: 'cors',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ text })
                    });
                } catch (err) {
                    console.error('[Voice TTS] Error sending speech request:', err);
                    setPlaybackState("idle");
                }
            }, true);

            parent.insertBefore(voiceBtn, copyBtn);
        });
    }

    const observer = new MutationObserver(() => {
        if (disposed || injectionTimer !== null) return;
        // Yield to rendering and combine streaming/React mutations into one scan.
        injectionTimer = setTimeout(scan, 50);
    });
    const observe = () => observer.observe(document.body, { childList: true, subtree: true });
    function scan() {
        injectionTimer = null;
        if (disposed) return;
        // Our own button insertion must not schedule another observer callback.
        observer.disconnect();
        try {
            injectVoiceButtons();
        } finally {
            if (!disposed) observe();
        }
    }
    window.__agy_voice_controller = {
        version: VERSION,
        dispose() {
            disposed = true;
            observer.disconnect();
            clearTimeout(injectionTimer);
            clearTimeout(reconnectTimer);
            if (socket) {
                socket.onclose = null;
                socket.onmessage = null;
                socket.close();
            }
            document.querySelectorAll('.agy-voice-btn').forEach(btn => btn.remove());
            document.getElementById('agy-floating-control-pill')?.remove();
            delete window.__agy_voice_controller;
        }
    };
    window.__agy_voice_observer = observer;
    setPlaybackState("idle");
    scan();
    return "Injected with Pause/Resume and MPRIS controls successfully";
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
                        t_type = target.get("type")
                        t_url = target.get("url", "")
                        t_title = target.get("title", "")
                        if t_type == "page" and (
                            t_url.startswith("https://127.0.0.1:")
                            or "antigravity" in t_title.lower()
                        ):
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
            async with asyncio.timeout(5):
                while True:
                    data = json.loads(await ws.recv())
                    if data.get("id") == payload["id"]:
                        result = data.get("result", {})
                        return not (data.get("error") or result.get("exceptionDetails"))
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
