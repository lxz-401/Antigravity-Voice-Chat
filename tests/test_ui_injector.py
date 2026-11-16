"""Regression checks using a real Chromium MutationObserver/event loop.

Run: .venv/bin/python -m unittest discover -s tests -v
Set CHROME_BIN if Chromium/Chrome is not installed on PATH.
"""
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import aiohttp
import websockets

from core.ui_injector import INJECTION_JS, inject_into_antigravity


class InjectorBrowserTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        chrome = os.environ.get("CHROME_BIN") or shutil.which("google-chrome") or shutil.which("google-chrome-stable") or shutil.which("chromium")
        if not chrome:
            self.skipTest("Chromium not installed; set CHROME_BIN")
        self.profile = tempfile.TemporaryDirectory(prefix="voice-injector-test-")
        self.browser = subprocess.Popen(
            [chrome, "--headless=new", "--disable-gpu", "--no-first-run",
             "--remote-debugging-port=0", f"--user-data-dir={self.profile.name}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        port_file = Path(self.profile.name) / "DevToolsActivePort"
        for _ in range(100):
            if port_file.exists():
                break
            await asyncio.sleep(.05)
        self.assertTrue(port_file.exists(), "Chromium did not start")
        port = port_file.read_text().splitlines()[0]
        async with aiohttp.ClientSession() as client:
            async with client.get(f"http://127.0.0.1:{port}/json/list") as response:
                targets = await response.json()
        self.ws = await websockets.connect(next(t["webSocketDebuggerUrl"] for t in targets if t["type"] == "page"), close_timeout=.5)
        self.request_id = 0
        await self.evaluate('''
            document.body.innerHTML = '<div id="messages"><div id="row"><button aria-label="Copy" class="agy-button">Copy</button></div></div>';
            window.sockets = [];
            window.WebSocket = class {
                constructor() { this.closed = false; window.sockets.push(this); }
                close() { this.closed = true; }
            };
            window.fetch = async () => ({ok: true});
        ''')

    async def asyncTearDown(self):
        if hasattr(self, "ws"):
            await self.ws.close()
        if hasattr(self, "browser"):
            self.browser.terminate()
            await asyncio.to_thread(self.browser.wait, 5)
        if hasattr(self, "profile"):
            self.profile.cleanup()

    async def evaluate(self, expression):
        self.request_id += 1
        await self.ws.send(json.dumps({"id": self.request_id, "method": "Runtime.evaluate", "params": {
            "expression": expression, "returnByValue": True,
        }}))
        async with asyncio.timeout(3):
            while True:
                result = json.loads(await self.ws.recv())
                if result.get("id") == self.request_id:
                    self.assertNotIn("error", result)
                    self.assertNotIn("exceptionDetails", result["result"])
                    return result["result"]["result"].get("value")

    async def test_dom_change_does_not_starve_browser(self):
        await self.evaluate(INJECTION_JS)
        await self.evaluate("document.body.appendChild(document.createElement('div')); 'changed'")
        await asyncio.sleep(.15)
        self.assertEqual(await self.evaluate('document.querySelectorAll(".agy-voice-btn").length'), 1)

    async def test_injection_settles_and_preserves_controls_across_updates(self):
        await self.evaluate(INJECTION_JS)
        # The old observer removes/reinserts its own buttons forever, starving
        # the next CDP evaluation and browser timers as soon as a Copy appears.
        await asyncio.sleep(.2)
        self.assertEqual(await self.evaluate('document.querySelectorAll(".agy-voice-btn").length'), 1)
        await self.evaluate('window.originalButton = document.querySelector(".agy-voice-btn")')
        for _ in range(3):
            await self.evaluate(INJECTION_JS)
        self.assertEqual(await self.evaluate('window.sockets.length'), 1)
        self.assertTrue(await self.evaluate('window.originalButton === document.querySelector(".agy-voice-btn")'))
        await self.evaluate('''
            document.getElementById('messages').insertAdjacentHTML('beforeend', '<div id="row2"><button aria-label="Copy" class="agy-button">Copy</button></div>');
        ''')
        await asyncio.sleep(.15)
        self.assertEqual(await self.evaluate('document.querySelectorAll(".agy-voice-btn").length'), 2)
        await self.evaluate('''
            window.changes = 0;
            window.testObserver = new MutationObserver(records => window.changes += records.length);
            window.testObserver.observe(document.body, {childList:true, subtree:true});
            for (let i=0; i<10; i++) window.sockets[0].onmessage({data:JSON.stringify({type:'status',state:'idle'})});
        ''')
        await asyncio.sleep(.15)
        self.assertEqual(await self.evaluate('window.changes'), 0)
        await self.evaluate('''
            window.testObserver.disconnect();
            document.querySelector('#row2 button[aria-label="Copy"]').replaceWith(Object.assign(document.createElement('button'), {className:'agy-button'}));
            document.querySelector('#row2 button.agy-button:not(.agy-voice-btn)').setAttribute('aria-label','Copy');
        ''')
        await asyncio.sleep(.15)
        self.assertEqual(await self.evaluate('document.querySelectorAll(".agy-voice-btn").length'), 2)
        await self.evaluate("window.sockets[0].onmessage({data:JSON.stringify({type:'status',state:'speaking'})})")
        self.assertTrue(await self.evaluate("document.getElementById('agy-pill-pause-btn').innerText.includes('Pauza')"))
        await self.evaluate("window.sockets[0].onmessage({data:JSON.stringify({type:'status',state:'paused'})})")
        self.assertTrue(await self.evaluate("document.getElementById('agy-pill-pause-btn').innerText.includes('Davom')"))
        await self.evaluate('window.sockets[0].onclose(); window.__agy_voice_controller.dispose()')
        self.assertTrue(await self.evaluate('window.sockets[0].closed'))
        await self.evaluate(INJECTION_JS)
        self.assertEqual(await self.evaluate('window.sockets.length'), 2)
        self.assertEqual(await self.evaluate('document.querySelectorAll(".agy-voice-btn").length'), 2)


class InjectorResponseTests(unittest.IsolatedAsyncioTestCase):
    async def test_javascript_exception_reports_failure(self):
        ws = AsyncMock()
        ws.recv.return_value = json.dumps({"id": 101, "result": {"exceptionDetails": {"text": "failed"}}})
        connection = AsyncMock()
        connection.__aenter__.return_value = ws
        with patch('core.ui_injector.get_devtools_info', return_value=(1234, '')), \
             patch('core.ui_injector.get_main_page_ws_url', new=AsyncMock(return_value='ws://localhost/test')), \
             patch('core.ui_injector.websockets.connect', return_value=connection):
            self.assertFalse(await inject_into_antigravity())
