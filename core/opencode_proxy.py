"""
OpenCode Web Reverse Proxy.
Runs a transparent proxy on port 49375 forwarding to OpenCode Web (http://172.18.0.1:49374)
with auto-injection of opencode-voice.js and CSP relaxation for zero-extension voice support.
"""

import asyncio
import base64
import json
import logging
import os
import aiohttp
from aiohttp import web

logger = logging.getLogger("opencode_proxy")

UPSTREAM_URL = "http://127.0.0.1:49373"
INJECTION_TAG = '<script defer src="http://127.0.0.1:8765/static/opencode-voice.js"></script>'

proxy_runner = None


def get_opencode_auth_header():
    for p in (
        os.path.expanduser("~/.local/state/opencode/service.json"),
        os.path.expanduser("~/.config/opencode/service.json"),
    ):
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    pwd = data.get("password")
                    if pwd:
                        cred = base64.b64encode(f"opencode:{pwd}".encode()).decode()
                        return f"Basic {cred}"
            except Exception:
                pass
    return None


async def proxy_handler(request: web.Request) -> web.StreamResponse:
    # Handle WebSocket requests
    if request.headers.get("Upgrade", "").lower() == "websocket":
        ws_server = web.WebSocketResponse()
        await ws_server.prepare(request)

        upstream_ws_url = UPSTREAM_URL.replace("http://", "ws://").replace("https://", "wss://") + request.rel_url.raw_path
        if request.rel_url.raw_query_string:
            upstream_ws_url += "?" + request.rel_url.raw_query_string

        headers = {k: v for k, v in request.headers.items() if k.lower() not in ("host", "upgrade", "connection", "sec-websocket-key", "sec-websocket-version")}
        if "authorization" not in {k.lower(): v for k, v in headers.items()}:
            auth = get_opencode_auth_header()
            if auth:
                headers["Authorization"] = auth

        async with aiohttp.ClientSession() as session:
            try:
                async with session.ws_connect(upstream_ws_url, headers=headers) as ws_client:
                    async def client_to_server():
                        async for msg in ws_client:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                await ws_server.send_str(msg.data)
                            elif msg.type == aiohttp.WSMsgType.BINARY:
                                await ws_server.send_bytes(msg.data)
                            elif msg.type == aiohttp.WSMsgType.CLOSE:
                                await ws_server.close()
                                break

                    async def server_to_client():
                        async for msg in ws_server:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                await ws_client.send_str(msg.data)
                            elif msg.type == aiohttp.WSMsgType.BINARY:
                                await ws_client.send_bytes(msg.data)
                            elif msg.type == aiohttp.WSMsgType.CLOSE:
                                await ws_client.close()
                                break

                    await asyncio.gather(client_to_server(), server_to_client())
            except Exception as e:
                logger.error(f"WebSocket proxy error: {e}")
                await ws_server.close()
        return ws_server

    # Standard HTTP requests
    target_url = UPSTREAM_URL + request.rel_url.raw_path
    if request.rel_url.raw_query_string:
        target_url += "?" + request.rel_url.raw_query_string

    headers = {k: v for k, v in request.headers.items() if k.lower() != "host"}
    headers["Host"] = "127.0.0.1:49373"

    if "authorization" not in {k.lower(): v for k, v in headers.items()}:
        auth = get_opencode_auth_header()
        if auth:
            headers["Authorization"] = auth

    body = await request.read() if request.can_read_body else None

    timeout = aiohttp.ClientTimeout(total=None, sock_read=None)
    connector = aiohttp.TCPConnector(force_close=False, enable_cleanup_closed=True)

    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        try:
            async with session.request(
                method=request.method,
                url=target_url,
                headers=headers,
                data=body,
                allow_redirects=False,
            ) as resp:
                resp_headers = {}
                for k, v in resp.headers.items():
                    lower_k = k.lower()
                    if lower_k in (
                        "content-security-policy",
                        "content-security-policy-report-only",
                        "content-encoding",
                        "transfer-encoding",
                        "content-length",
                        "content-type",
                    ):
                        continue
                    resp_headers[k] = v

                content_type = resp.headers.get("Content-Type", "")

                # Inject voice script into HTML
                if "text/html" in content_type:
                    content = await resp.text()
                    if "</head>" in content:
                        content = content.replace("</head>", f"  {INJECTION_TAG}\n</head>", 1)
                    elif "</body>" in content:
                        content = content.replace("</body>", f"  {INJECTION_TAG}\n</body>", 1)
                    else:
                        content += f"\n{INJECTION_TAG}"

                    resp_headers["Content-Length"] = str(len(content.encode("utf-8")))
                    resp_headers["Access-Control-Allow-Origin"] = "*"
                    return web.Response(text=content, status=resp.status, headers=resp_headers, content_type="text/html", charset="utf-8")

                # Stream other responses (SSE, JSON, Assets, etc.)
                if content_type:
                    client_resp = web.StreamResponse(status=resp.status, headers=resp_headers)
                    client_resp.content_type = content_type
                else:
                    client_resp = web.StreamResponse(status=resp.status, headers=resp_headers)

                await client_resp.prepare(request)
                try:
                    async for chunk in resp.content.iter_any():
                        await client_resp.write(chunk)
                        await client_resp.drain()
                    await client_resp.write_eof()
                except (ConnectionResetError, aiohttp.ClientConnectionError, asyncio.CancelledError):
                    pass
                return client_resp
        except (ConnectionResetError, aiohttp.ClientConnectionError, asyncio.CancelledError):
            return web.Response(status=499, text="Client Closed Connection")
        except Exception as e:
            logger.error(f"HTTP proxy error for {target_url}: {e}")
            return web.Response(status=502, text=f"OpenCode Proxy Error: {e}")


async def start_proxy_server(host="0.0.0.0", port=49374):
    global proxy_runner
    app = web.Application()
    app.router.add_route("*", "/{path:.*}", proxy_handler)

    proxy_runner = web.AppRunner(app)
    await proxy_runner.setup()

    # Bind primary port 49374
    try:
        site_main = web.TCPSite(proxy_runner, host, 49374)
        await site_main.start()
        logger.info(f"OpenCode Voice Proxy listening on http://{host}:49374 -> {UPSTREAM_URL}")
    except Exception as e:
        logger.error(f"Failed to bind proxy to port 49374: {e}")

    # Also bind secondary port 49375 for compatibility
    try:
        site_alt = web.TCPSite(proxy_runner, host, 49375)
        await site_alt.start()
        logger.info(f"OpenCode Voice Proxy also listening on http://{host}:49375 -> {UPSTREAM_URL}")
    except Exception as e:
        logger.warning(f"Could not bind proxy to port 49375: {e}")


async def stop_proxy_server():
    global proxy_runner
    if proxy_runner:
        await proxy_runner.cleanup()
        proxy_runner = None
