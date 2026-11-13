"""
UI Injector for Antigravity Desktop.
Injects a native speaker button next to the 'Copy' and 'Thumbs' buttons
in Antigravity's chat interface via Chrome DevTools Protocol (CDP).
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
    except Exception as e:
        print(f"[UI Injector] Error reading DevToolsActivePort: {e}")
    return None, None


INJECTION_JS = r"""
(() => {
    if (window.__antigravity_voice_injected) {
        return "Already injected";
    }
    window.__antigravity_voice_injected = true;

    function injectVoiceButtons() {
        const copyButtons = document.querySelectorAll('button[aria-label="Copy"].agy-button');
        copyButtons.forEach(copyBtn => {
            const parent = copyBtn.parentElement;
            if (!parent || parent.querySelector('.agy-voice-btn')) return;

            const voiceBtn = document.createElement('button');
            voiceBtn.className = copyBtn.className + ' agy-voice-btn';
            voiceBtn.setAttribute('aria-label', 'Speak message');
            voiceBtn.setAttribute('title', "Ovozda o'qish (TTS)");
            voiceBtn.style.marginRight = '2px';
            voiceBtn.innerHTML = `
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 -960 960 960" fill="currentColor" class="h-4 w-4">
                    <path d="M560-131v-82q90-26 145-100t55-167q0-93-55-167T560-747v-82q124 28 202 125.5T840-480q0 126-78 223.5T560-131ZM120-360v-240h160l200-200v640L280-360H120Zm440 40v-320q46 17 73 56.5t27 83.5q0 44-27 83.5T560-320Z"/>
                </svg>
            `;

            voiceBtn.onclick = async (e) => {
                e.preventDefault();
                e.stopPropagation();

                const originalColor = voiceBtn.style.color;
                voiceBtn.style.color = '#8b5cf6'; // Violet pulse

                const container = voiceBtn.closest('.scroll-mt-4');
                let text = "";
                if (container && container.children.length >= 2) {
                    text = container.children[1].innerText || "";
                } else if (container) {
                    text = container.innerText || "";
                }

                // Clean header info if present
                text = text.replace(/^Agent said\s*/i, '').replace(/^Worked for[^\n]*\n+/i, '').trim();

                try {
                    await fetch('http://127.0.0.1:8765/api/speak', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ text })
                    });
                } catch (err) {
                    console.error('[Voice TTS] Error sending speech request:', err);
                }

                setTimeout(() => {
                    voiceBtn.style.color = originalColor;
                }, 2000);
            };

            parent.insertBefore(voiceBtn, copyBtn);
        });
    }

    // Run initial scan
    injectVoiceButtons();

    // Observe DOM mutations to catch new messages as they appear
    const observer = new MutationObserver(() => {
        injectVoiceButtons();
    });

    observer.observe(document.body, { childList: true, subtree: true });
    return "Injected MutationObserver successfully";
})()
"""


async def get_main_page_ws_url(port: int) -> str | None:
    url = f"http://127.0.0.1:{port}/json/list"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=3) as resp:
                if resp.status == 200:
                    targets = await resp.json()
                    # Find page target that matches the Antigravity main UI
                    for target in targets:
                        if target.get("type") == "page" and "Antigravity" in target.get("title", ""):
                            return target.get("webSocketDebuggerUrl")
                    # Fallback to any valid page
                    for target in targets:
                        if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
                            return target.get("webSocketDebuggerUrl")
    except Exception as e:
        print(f"[UI Injector] Failed to get CDP targets: {e}")
    return None


async def inject_into_antigravity():
    port, _ = get_devtools_info()
    if not port:
        print("[UI Injector] DevToolsActivePort not found. Is Antigravity running?")
        return False

    ws_url = await get_main_page_ws_url(port)
    if not ws_url:
        print("[UI Injector] Could not find Antigravity page target.")
        return False

    print(f"[UI Injector] Connecting to CDP target: {ws_url}")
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
            result_val = data.get("result", {}).get("result", {}).get("value")
            print(f"[UI Injector] Result: {result_val}")
            return True
    except Exception as e:
        print(f"[UI Injector] Error during injection: {e}")
        return False


async def run_injector_daemon():
    """Continuously ensures the buttons remain injected across window reloads."""
    print("[UI Injector] Daemon started. Monitoring Antigravity UI...")
    while True:
        try:
            await inject_into_antigravity()
        except Exception as e:
            pass
        await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(inject_into_antigravity())
