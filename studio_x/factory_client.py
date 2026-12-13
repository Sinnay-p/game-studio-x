"""Small same-origin status client; no client-side execution or secret handling."""

FACTORY_SCRIPT = r"""
(() => {
  const panel = document.getElementById('factory-observation');
  if (!panel) return;
  const toggle = document.getElementById('factory-toggle');
  const status = document.getElementById('factory-status');
  const note = document.getElementById('factory-update-note');
  const stages = ['design', 'asset_plan', 'vertical_slice', 'qa', 'package'];
  let paused = false, timer = null, pending = false, finished = false;
  toggle.hidden = false;
  function schedule() {
    clearTimeout(timer);
    if (!finished && !paused && !document.hidden) timer = setTimeout(poll, 3000);
  }
  async function poll() {
    if (finished || paused || document.hidden || pending) return;
    pending = true;
    try {
      const response = await fetch(panel.dataset.url, {cache: 'no-store', credentials: 'same-origin'});
      if (!response.ok) throw new Error('Unavailable');
      const data = await response.json();
      status.textContent = data.label;
      stages.forEach(stage => {
        let label = 'Pending';
        if (data.completed.includes(stage)) label = 'Complete';
        else if (stage === data.next_stage) {
          if (data.active) label = 'Active / awaiting receipt';
          else if (data.state === 'failed') label = 'Failed';
          else if (data.state === 'interrupted') label = 'Interrupted / unknown';
        }
        document.getElementById('factory-stage-' + stage).textContent = label;
      });
      finished = !data.active;
      if (finished) toggle.hidden = true;
      note.textContent = data.active ? 'Stage activity observed in this server; completion awaits a receipt.' : 'No active worker observed. Recorded evidence only. Refresh status for current checkpoint guidance.';
      if (data.download_ready && !document.getElementById('factory-download')) {
        const a = document.createElement('a');
        a.id = 'factory-download';
        a.className = 'factory-action';
        a.href = data.download_url;
        a.textContent = 'Download Godot source ZIP';
        document.getElementById('factory-result-action').append(a);
      }
    } catch {
      note.textContent = 'Status unavailable. Last observation retained; retrying when visible.';
    } finally {
      pending = false;
      schedule();
    }
  }
  toggle.addEventListener('click', () => {
    paused = !paused;
    toggle.textContent = paused ? 'Resume updates' : 'Pause updates';
    clearTimeout(timer);
    if (!paused) poll();
  });
  document.addEventListener('visibilitychange', () => {
    clearTimeout(timer);
    if (!document.hidden && !paused) poll();
  });
  schedule();
})();
"""
