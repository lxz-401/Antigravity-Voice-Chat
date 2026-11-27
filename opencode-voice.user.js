// ==UserScript==
// @name         OpenCode Web Voice Chat
// @namespace    https://github.com/Antigravity/voice-chat
// @version      1.0.0
// @description  Adds native TTS voice playback with pause/resume and code block skipping to OpenCode Web
// @match        http://172.18.0.1:49374/*
// @match        http://localhost:49374/*
// @match        http://127.0.0.1:49374/*
// @grant        none
// @run-at       document-idle
// ==/UserScript==

/**
 * OpenCode Web Voice Chat Userscript
 * Integrates OpenCode Web UI with Antigravity Voice Chat backend (http://127.0.0.1:8765).
 */

(function () {
    if (window.__opencode_voice_initialized) {
        return;
    }
    window.__opencode_voice_initialized = true;

    const BACKEND_HTTP = 'http://127.0.0.1:8765';
    const BACKEND_WS = 'ws://127.0.0.1:8765/ws';

    // SVG Icons
    const SPEAKER_ICON = `
        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
            <path d="M14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77zm-2.5-1.73L6.88 6H3c-.55 0-1 .45-1 1v10c0 .55.45 1 1 1h3.88l4.62 4.5c.67.65 1.5-.04 1.5-.75V2.25c0-.79-.83-1.4-1.5-.75zm4.5 10.5c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02z"/>
        </svg>
    `;

    const PAUSE_ICON = `
        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
            <path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/>
        </svg>
    `;

    const RESUME_ICON = `
        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
            <path d="M8 5v14l11-7z"/>
        </svg>
    `;

    const STOP_ICON = `
        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
            <rect x="5" y="5" width="14" height="14" rx="2"/>
        </svg>
    `;

    let currentState = 'idle'; // 'idle', 'speaking', 'paused'
    let currentSpeakingBtn = null;
    let ws = null;
    let reconnectTimeout = null;

    // Floating Control Pill
    function updateFloatingPill(state) {
        let pill = document.getElementById('opencode-voice-pill');
        if (state === 'speaking' || state === 'paused') {
            if (!pill) {
                pill = document.createElement('div');
                pill.id = 'opencode-voice-pill';
                pill.style.cssText = `
                    position: fixed;
                    bottom: 84px;
                    right: 28px;
                    z-index: 999999;
                    display: flex;
                    align-items: center;
                    gap: 8px;
                    padding: 6px 14px;
                    background: rgba(24, 27, 34, 0.95);
                    backdrop-filter: blur(8px);
                    border: 1px solid rgba(139, 92, 246, 0.4);
                    border-radius: 9999px;
                    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5), 0 0 12px rgba(139, 92, 246, 0.25);
                    font-family: inherit;
                    user-select: none;
                    transition: all 0.2s ease;
                `;

                // Pause / Resume Button
                const pauseBtn = document.createElement('button');
                pauseBtn.id = 'opencode-pill-pause-btn';
                pauseBtn.type = 'button';
                pauseBtn.style.cssText = `
                    display: flex;
                    align-items: center;
                    gap: 6px;
                    background: rgba(139, 92, 246, 0.2);
                    border: 1px solid rgba(139, 92, 246, 0.5);
                    border-radius: 9999px;
                    color: #c4b5fd;
                    padding: 4px 12px;
                    font-size: 12px;
                    font-weight: 600;
                    cursor: pointer;
                    transition: all 0.15s ease;
                `;
                pauseBtn.onclick = async (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    await fetch(`${BACKEND_HTTP}/api/toggle-pause`, { method: 'POST', mode: 'cors' });
                };

                // Stop Button
                const stopBtn = document.createElement('button');
                stopBtn.id = 'opencode-pill-stop-btn';
                stopBtn.type = 'button';
                stopBtn.style.cssText = `
                    display: flex;
                    align-items: center;
                    gap: 6px;
                    background: rgba(239, 68, 68, 0.15);
                    border: 1px solid rgba(239, 68, 68, 0.4);
                    border-radius: 9999px;
                    color: #fca5a5;
                    padding: 4px 12px;
                    font-size: 12px;
                    font-weight: 600;
                    cursor: pointer;
                    transition: all 0.15s ease;
                `;
                stopBtn.innerHTML = `${STOP_ICON} <span>To'xtatish</span>`;
                stopBtn.onclick = async (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    await fetch(`${BACKEND_HTTP}/api/stop`, { method: 'POST', mode: 'cors' });
                };

                pill.appendChild(pauseBtn);
                pill.appendChild(stopBtn);
                document.body.appendChild(pill);
            }

            const pauseBtn = document.getElementById('opencode-pill-pause-btn');
            if (pauseBtn) {
                if (state === 'speaking') {
                    pauseBtn.innerHTML = `${PAUSE_ICON} <span>Pauza</span>`;
                    pauseBtn.style.color = '#c4b5fd';
                    pauseBtn.style.background = 'rgba(139, 92, 246, 0.2)';
                    pauseBtn.style.borderColor = 'rgba(139, 92, 246, 0.5)';
                } else {
                    pauseBtn.innerHTML = `${RESUME_ICON} <span>Davom ettirish</span>`;
                    pauseBtn.style.color = '#fef08a';
                    pauseBtn.style.background = 'rgba(234, 179, 8, 0.2)';
                    pauseBtn.style.borderColor = 'rgba(234, 179, 8, 0.5)';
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
        currentState = state;
        updateFloatingPill(state);

        const allButtons = document.querySelectorAll('.opencode-voice-btn');
        if (state === 'idle') {
            allButtons.forEach(btn => {
                btn.innerHTML = SPEAKER_ICON;
                btn.style.color = 'inherit';
                btn.style.opacity = '0.7';
                btn.style.background = 'transparent';
                btn.dataset.state = 'idle';
                btn.setAttribute('title', "Ovozda o'qish (TTS)");
            });
            currentSpeakingBtn = null;
        } else if (state === 'speaking') {
            const btn = activeBtn || currentSpeakingBtn;
            if (btn) {
                currentSpeakingBtn = btn;
                btn.innerHTML = PAUSE_ICON;
                btn.style.color = '#8b5cf6';
                btn.style.opacity = '1';
                btn.style.background = 'rgba(139, 92, 246, 0.15)';
                btn.dataset.state = 'speaking';
                btn.setAttribute('title', "Pauza qilish");
            }
        } else if (state === 'paused') {
            const btn = activeBtn || currentSpeakingBtn;
            if (btn) {
                currentSpeakingBtn = btn;
                btn.innerHTML = RESUME_ICON;
                btn.style.color = '#eab308';
                btn.style.opacity = '1';
                btn.style.background = 'rgba(234, 179, 8, 0.15)';
                btn.dataset.state = 'paused';
                btn.setAttribute('title', "Davom ettirish");
            }
        }
    }

    // Connect to WebSocket for state synchronization
    function connectWS() {
        try {
            ws = new WebSocket(BACKEND_WS);
            ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    if (data.type === 'status') {
                        setPlaybackState(data.state);
                    }
                } catch (err) {}
            };
            ws.onclose = () => {
                reconnectTimeout = setTimeout(connectWS, 3000);
            };
            ws.onerror = () => {
                if (ws) ws.close();
            };
        } catch (e) {
            reconnectTimeout = setTimeout(connectWS, 3000);
        }
    }
    connectWS();

    // Extract text from OpenCode text-part cleanly without code blocks
    function extractCleanText(textPart) {
        const md = textPart.querySelector('[data-component="markdown"]') || textPart;
        const clone = md.cloneNode(true);

        // Completely remove fenced code blocks (<pre>), highlights, toolbar, scripts, styles, buttons, svgs
        clone.querySelectorAll('style, script, pre, .highlights, [data-slot="markdown-code-toolbar"], [data-component*="code-block"], [class*="code-block"], svg, button, .sr-only, [aria-hidden="true"]').forEach(el => el.remove());

        let text = clone.innerText || "";
        // Clean CSS comments, headers, UI tokens
        text = text.replace(/\/\*[\s\S]*?\*\//g, '');
        text = text.replace(/^(Agent|You)\s+said\b[^\n]*\n*/gim, '');
        text = text.replace(/^(Worked|Thought)\s+for\s+[^\n]*\n*/gim, '');
        text = text.replace(/^\d+\s+(seconds?|minutes?|hours?|days?|[smhd])\s+ago[^\n]*\n*/gim, '');
        text = text.replace(/^\d+\s+files?\s+changed[^\n]*\n*/gim, '');
        text = text.replace(/^\s*Review\s*$/gim, '');
        return text.trim();
    }

    // Inject voice buttons into OpenCode assistant text parts
    function injectVoiceButtons() {
        const textParts = document.querySelectorAll('[data-component="text-part"]');
        textParts.forEach(tp => {
            if (tp.querySelector('.opencode-voice-btn')) return;

            // Ensure an actions row exists
            let wrapper = tp.querySelector('[data-slot="text-part-copy-wrapper"]') || tp.querySelector('[data-slot="text-part-voice-wrapper"]');
            if (!wrapper) {
                wrapper = document.createElement('div');
                wrapper.setAttribute('data-slot', 'text-part-voice-wrapper');
                wrapper.style.cssText = 'display: flex; align-items: center; margin-top: 8px; gap: 4px;';
                tp.appendChild(wrapper);
            }

            const voiceBtn = document.createElement('button');
            voiceBtn.type = 'button';
            voiceBtn.className = 'opencode-voice-btn';
            voiceBtn.setAttribute('data-component', 'icon-button-v2');
            voiceBtn.setAttribute('data-size', 'small');
            voiceBtn.setAttribute('data-variant', 'ghost-muted');
            voiceBtn.setAttribute('aria-label', "Ovozda o'qish (TTS)");
            voiceBtn.setAttribute('title', "Ovozda o'qish (TTS)");
            voiceBtn.dataset.state = 'idle';
            voiceBtn.style.cssText = `
                display: inline-flex;
                align-items: center;
                justify-content: center;
                width: 28px;
                height: 28px;
                padding: 4px;
                border-radius: 6px;
                border: none;
                background: transparent;
                color: inherit;
                opacity: 0.7;
                cursor: pointer;
                transition: opacity 0.15s ease, background 0.15s ease, color 0.15s ease;
            `;
            voiceBtn.innerHTML = SPEAKER_ICON;

            voiceBtn.onmouseenter = () => {
                if (voiceBtn.dataset.state === 'idle') {
                    voiceBtn.style.opacity = '1';
                    voiceBtn.style.background = 'rgba(139, 92, 246, 0.15)';
                }
            };
            voiceBtn.onmouseleave = () => {
                if (voiceBtn.dataset.state === 'idle') {
                    voiceBtn.style.opacity = '0.7';
                    voiceBtn.style.background = 'transparent';
                }
            };

            voiceBtn.addEventListener('click', async (e) => {
                e.preventDefault();
                e.stopPropagation();

                // If currently speaking or paused for THIS button, toggle pause/resume
                if (currentSpeakingBtn === voiceBtn) {
                    if (currentState === 'speaking') {
                        await fetch(`${BACKEND_HTTP}/api/pause`, { method: 'POST', mode: 'cors' });
                        return;
                    } else if (currentState === 'paused') {
                        await fetch(`${BACKEND_HTTP}/api/resume`, { method: 'POST', mode: 'cors' });
                        return;
                    }
                }

                // If another message was playing, stop it first
                if (currentState !== 'idle') {
                    await fetch(`${BACKEND_HTTP}/api/stop`, { method: 'POST', mode: 'cors' });
                }

                const text = extractCleanText(tp);
                if (!text) return;

                setPlaybackState('speaking', voiceBtn);

                try {
                    await fetch(`${BACKEND_HTTP}/api/speak`, {
                        method: 'POST',
                        mode: 'cors',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ text })
                    });
                } catch (err) {
                    console.error('[OpenCode Voice] Speak request failed:', err);
                    setPlaybackState('idle');
                }
            });

            // If a copy button exists, insert right before it
            const copyTrigger = wrapper.querySelector('[data-component="tooltip-v2-trigger"]') || wrapper.querySelector('button[aria-label*="Copy"]');
            if (copyTrigger) {
                wrapper.insertBefore(voiceBtn, copyTrigger);
            } else {
                wrapper.appendChild(voiceBtn);
            }
        });
    }

    // MutationObserver to automatically inject on message streaming and navigation
    let debounceTimer = null;
    const observer = new MutationObserver(() => {
        if (debounceTimer) clearTimeout(debounceTimer);
        debounceTimer = setTimeout(injectVoiceButtons, 100);
    });

    function start() {
        if (!document.body) return;
        observer.observe(document.body, { childList: true, subtree: true });
        injectVoiceButtons();
        setTimeout(injectVoiceButtons, 500);
        setTimeout(injectVoiceButtons, 1500);
        setTimeout(injectVoiceButtons, 3000);
    }

    if (document.readyState === 'loading' || !document.body) {
        document.addEventListener('DOMContentLoaded', start);
    } else {
        start();
    }
})();
