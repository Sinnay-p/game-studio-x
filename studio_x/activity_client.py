"""Static same-origin activity polling client; no game data is embedded in code."""

ACTIVITY_SCRIPT = r""""use strict";
(() => {
    const panel = document.getElementById("agent-activity");
    if (!panel) return;
    const button = document.getElementById("activity-toggle");
    const status = document.getElementById("activity-status");
    const events = document.getElementById("activity-events");
    let paused = false;
    let timer;
    let controller;
    let generation = 0;
    let previous = null;
    const interval = 3000;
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
        if (!data.events.length) {
            const empty = document.createElement("li");
            empty.textContent = data.state === "not_recorded" ? "No audit log recorded yet." :
                "No matching events in the recent audit window.";
            fragment.append(empty);
        } else {
            for (const event of [...data.events].reverse()) {
                const item = document.createElement("li");
                const agent = document.createElement("strong");
                agent.textContent = event.agent;
                const timestamp = document.createElement("small");
                timestamp.textContent = event.timestamp + " · upstream local time";
                item.append(agent, " — " + (event.event === "invoked" ? "Invoked" : "Completed"), timestamp);
                fragment.append(item);
            }
        }
        events.replaceChildren(fragment);
        document.getElementById("activity-window").hidden = !data.truncated;
    }
    async function poll() {
        if (paused || document.hidden) return;
        const current = ++generation;
        const request = new AbortController();
        controller = request;
        const abortTimer = setTimeout(() => request.abort(), 5000);
        try {
            const response = await fetch(panel.dataset.activityUrl, {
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
                status.textContent = "Activity unavailable · showing last observation; retrying";
        } finally {
            clearTimeout(abortTimer);
            if (current === generation) {
                controller = null;
                if (!paused && !document.hidden) timer = setTimeout(poll, interval);
            }
        }
    }
    button.hidden = false;
    button.addEventListener("click", () => {
        paused = !paused;
        stop();
        button.textContent = paused ? "Resume activity updates" : "Pause activity updates";
        status.textContent = paused ? "Automatic updates paused" : "Checking activity…";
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
