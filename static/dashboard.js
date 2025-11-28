// // dashboard.js (works with /api/agents)
// const REFRESH = 2000; // ms
// let avgChart;

// function formatTargetsStatus(statusObj){
//   // statusObj might be {target: {status, latency}, ...}
//   if(!statusObj) return "";
//   const names = Object.keys(statusObj);
//   if(names.length === 0) return "<div class='muted'>no targets</div>";
//   return names.map(n => {
//     const st = statusObj[n].status || "DOWN";
//     return `<div><strong>${n}</strong>: <span class="chip ${st === 'UP' ? 'up' : 'down'}">${st}</span></div>`;
//   }).join("");
// }

// async function updateDashboard(){
//   try{
//     const r = await fetch("/api/agents");
//     const data = await r.json();

//     const list = document.getElementById("pcList");
//     list.innerHTML = "";

//     const pcs = Object.keys(data || {});
//     document.getElementById("stat-total").textContent = pcs.length;

//     let online = 0, offline = 0;
//     let latSum = {};
//     let latCount = {};

//     for(const pc of pcs){
//       const info = data[pc] || {};
//       const status = info.status || {};
//       const last_seen = info.last_seen || "-";
//       // determine online by info.online or by presence of last_seen
//       const isOnline = info.online === true || !!info.last_seen;
//       if(isOnline) online++; else offline++;

//       // aggregate latency per target for avg chart
//       for(const t in status){
//         const lat = parseFloat(status[t].latency);
//         if(!isNaN(lat)){
//           latSum[t] = (latSum[t] || 0) + lat;
//           latCount[t] = (latCount[t] || 0) + 1;
//         }
//       }

//       const div = document.createElement("div");
//       div.className = "pc-row";
//       div.innerHTML = `
//         <div style="flex:1">
//           <a class="pc-link" href="/pc/${encodeURIComponent(pc)}"><div class="pc-name">${pc}</div></a>
//           <div class="targets-list">${formatTargetsStatus(status)}</div>
//         </div>
//         <div style="width:140px; text-align:right">
//           <div class="${isOnline ? 'chip up' : 'chip down'}">${isOnline ? 'ONLINE':'OFFLINE'}</div>
//           <div class="small" style="margin-top:6px">Last: ${last_seen}</div>
//         </div>
//       `;
//       list.appendChild(div);
//     }

//     document.getElementById("stat-online").textContent = online;
//     document.getElementById("stat-offline").textContent = pcs.length - online;

//     // build average latency dataset
//     const labels = Object.keys(latSum);
//     const avgs = labels.map(l => (latSum[l] / latCount[l]).toFixed(1));

//     if(!avgChart){
//       const ctx = document.getElementById("avgLatencyChart").getContext("2d");
//       avgChart = new Chart(ctx, {
//         type: "bar",
//         data: { labels: labels, datasets: [{ label: "Avg latency (ms)", data: avgs, backgroundColor: 'rgba(0,230,175,0.7)'}] },
//         options: {
//           plugins:{ legend:{ display:false }},
//           scales:{ y:{ beginAtZero:true } }
//         }
//       });
//     } else {
//       avgChart.data.labels = labels;
//       avgChart.data.datasets[0].data = avgs;
//       avgChart.update();
//     }
//   }catch(e){
//     console.error("Dashboard update error", e);
//   }
// }

// document.getElementById("searchBox").addEventListener("input", updateDashboard);
// updateDashboard();
// setInterval(updateDashboard, REFRESH);

function formatTargetsStatus(statusObj){
  if(!statusObj || Object.keys(statusObj).length === 0)
    return "<div class='muted'>no targets</div>";
  
  return Object.keys(statusObj).map(n => {
    const targetData = statusObj[n] || {};
    const st = targetData.status || "DOWN";
    return `<div><strong>${n}</strong>: <span class="chip ${st === 'UP' ? 'up' : 'down'}">${st}</span></div>`;
  }).join("");
}

async function updateDashboard(){
  try {
    const r = await fetch("/api/agents");
    const data = await r.json();

    const list = document.getElementById("pcList");
    list.innerHTML = "";

    let total = 0, onlineCount = 0;

    for(const pc in data){
      total++;
      const info = data[pc] || {};
      const agentOnline = info.online || false;

      if(agentOnline) onlineCount++;

      // Determine PC overall status: if agent is offline, targets are down
      const pcStatus = agentOnline ? 'ONLINE' : 'OFFLINE';

      const row = document.createElement("div");
      row.className = "pc-row";
      row.innerHTML = `
        <div style="flex:1">
          <a class="pc-link" href="/pc/${encodeURIComponent(pc)}"><div class="pc-name">${pc}</div></a>
          <div style="margin-top:4px;">
            <span class="chip ${agentOnline ? 'up' : 'down'}">AGENT ${pcStatus}</span>
          </div>
          <div class="targets-list" style="margin-top:4px">
            ${formatTargetsStatus(info.status)}
          </div>
        </div>
        <div style="width:140px; text-align:right">
          <div class="muted small">Last seen: ${info.last_seen || '-'}</div>
        </div>
      `;
      list.appendChild(row);
    }

    // Update top stats
    document.getElementById("stat-total").textContent = total;
    document.getElementById("stat-online").textContent = onlineCount;
    document.getElementById("stat-offline").textContent = total - onlineCount;

  } catch(e){
    console.error("Dashboard update error", e);
  }
}

document.getElementById("searchBox").addEventListener("input", updateDashboard);
updateDashboard();
setInterval(updateDashboard, 2000);
