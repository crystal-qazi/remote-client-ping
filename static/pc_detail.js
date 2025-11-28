const SAMPLE_WINDOW = 120;
const REFRESH = 1000;

let charts = {};
let buffers = {};
let labels = Array.from({length: SAMPLE_WINDOW}, (_,i)=>i % 5 === 0 ? `${i}s` : '');

function cssSafe(s){ return s.replace(/[^A-Za-z0-9_]/g,'_'); }

function ensureChartFor(target){
  if(charts[target]) return;
  const container = document.getElementById("graphsContainer");
  const wrapper = document.createElement("div");
  wrapper.className = "card";
  wrapper.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <div style="font-weight:700">${target}</div>
      <div class="muted">latest: <span id="latest_${cssSafe(target)}">-</span> ms</div>
    </div>
    <canvas id="chart_${cssSafe(target)}"></canvas>`;
  container.appendChild(wrapper);

  buffers[target] = Array(SAMPLE_WINDOW).fill(0);
  const ctx = document.getElementById(`chart_${cssSafe(target)}`).getContext('2d');
  const chart = new Chart(ctx, {
    type: 'line',
    data: { labels: labels.slice(), datasets:[{ label: target, data: buffers[target].slice(), borderColor:'#00e6af', tension:0.2, pointRadius:0 }] },
    options: { animation:false, responsive:true, scales:{ y:{ beginAtZero:true, suggestedMax:200 }}, plugins:{ legend:{ display:false }}}
  });
  charts[target] = chart;
}

async function fetchDetails(){
  try{
    const res = await fetch(`/api/pc/${encodeURIComponent(PC)}`);
    if(!res.ok) throw new Error("no pc");
    const data = await res.json();

    document.getElementById("lastSeen").textContent = `Last seen: ${data.last_seen || '-'}`;
    document.getElementById("overallStatus").textContent = data.online ? 'ONLINE' : 'OFFLINE';
    document.getElementById("downloadAll").href = `/logs/${encodeURIComponent(PC)}`;

    const tlist = document.getElementById("targetsList");
    tlist.innerHTML = '';

    for(const t of Object.keys(data.status || {})){
      const s = data.status[t];
      const statusHtml = `<div style="display:flex; justify-content:space-between; align-items:center;">
        <div><strong>${t}</strong></div>
        <div>
          <div class="${s.status === 'UP' ? 'chip up' : 'chip down'}">${s.status}</div>
          <div class="muted">${s.latency || '-'} ms</div>
        </div>
      </div>`;
      const node = document.createElement("div");
      node.className = 'card';
      node.innerHTML = statusHtml;
      tlist.appendChild(node);

      ensureChartFor(t);
      let val = parseFloat(s.latency);
      if(isNaN(val)) val = 0;

      const buf = buffers[t];
      buf.push(val);
      if(buf.length > SAMPLE_WINDOW) buf.shift();

      const chart = charts[t];
      chart.data.datasets[0].data = buf.slice(-SAMPLE_WINDOW);
      chart.update();

      document.getElementById(`latest_${cssSafe(t)}`).textContent = val === 0 ? '-' : val;
    }

    // Remove charts for deleted targets
    for(const t in charts){
      if(!(t in data.status)){
        const el = document.getElementById(`chart_${cssSafe(t)}`);
        if(el) el.closest('.card').remove();
        delete charts[t];
        delete buffers[t];
      }
    }

    // Logs
    const logsDiv = document.getElementById("logsContainer");
    try{
      const logsHtml = await fetch(`/logs/${encodeURIComponent(PC)}`).then(r=>r.text());
      logsDiv.innerHTML = logsHtml || "<div class='muted'>No logs</div>";
    }catch{
      logsDiv.innerHTML = "<div class='muted'>No logs</div>";
    }

  }catch(e){
    console.error("fetchDetails error", e);
  }
}

setInterval(fetchDetails, REFRESH);
fetchDetails();
