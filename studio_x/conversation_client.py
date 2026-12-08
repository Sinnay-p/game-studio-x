"""Static local conversation polling; no transcript data embedded in JavaScript."""

CONVERSATION_SCRIPT = r""""use strict";
(() => {
    const panel = document.getElementById("conversation-panel");
    if (!panel) return;
    const button = document.getElementById("conversation-toggle");
    const status = document.getElementById("conversation-status");
    const messages = document.getElementById("conversation-messages");
    const windowNote = document.getElementById("conversation-window");
    let paused = false, timer, controller, generation = 0, previous = null;
    function stop() {
        clearTimeout(timer);
        generation++;
        if (controller) controller.abort();
    }
    function render(data) {
        const signature = JSON.stringify(data);
        if (signature === previous) return;
        previous = signature;
        const fragment = document.createDocumentFragment();
        if (!data.messages.length) {
            const empty = document.createElement("p");
            empty.textContent = "No matching conversation text found. The session may not have started, or its transcript layout may be unsupported.";
            fragment.append(empty);
        }
        for (const message of data.messages) {
            const section = document.createElement("section");
            const heading = document.createElement("h2");
            heading.textContent = message.role === "user" ? "You" : "Claude";
            const text = document.createElement("p");
            text.className = "conversation-text";
            text.textContent = message.text;
            section.append(heading, text);
            fragment.append(section);
        }
        messages.replaceChildren(fragment);
        windowNote.hidden = !data.truncated;
    }
    async function poll() {
        if (paused || document.hidden) return;
        const current = ++generation;
        const request = new AbortController();
        controller = request;
        const deadline = setTimeout(() => request.abort(), 5000);
        try {
            const response = await fetch(panel.dataset.conversationUrl, {
                cache: "no-store", credentials: "same-origin", signal: request.signal,
                headers: {"Accept": "application/json"}, redirect: "error"
            });
            if (!response.ok) throw new Error("Observation unavailable");
            const data = await response.json();
            if (current !== generation || paused || document.hidden) return;
            render(data);
            status.textContent = "Automatic updates on · last checked " + new Date().toLocaleTimeString();
        } catch (error) {
            if (current === generation && !paused && !document.hidden)
                status.textContent = "Conversation unavailable · showing last observation; retrying";
        } finally {
            clearTimeout(deadline);
            if (current === generation) {
                controller = null;
                if (!paused && !document.hidden) timer = setTimeout(poll, 3000);
            }
        }
    }
    button.hidden = false;
    button.addEventListener("click", () => {
        paused = !paused;
        stop();
        button.textContent = paused ? "Resume conversation updates" : "Pause conversation updates";
        status.textContent = paused ? "Automatic updates paused" : "Checking conversation…";
        if (!paused) poll();
    });
    document.addEventListener("visibilitychange", () => {
        stop();
        if (!paused && !document.hidden) poll();
    });
    window.addEventListener("pagehide", stop);
    window.addEventListener("pageshow", event => { if (event.persisted) { stop(); poll(); } });
    poll();
})();
"""
