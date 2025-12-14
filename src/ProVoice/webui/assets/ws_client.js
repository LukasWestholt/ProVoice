console.log("WS client loaded");
document.addEventListener('DOMContentLoaded', () => {

    const socket = io('http://localhost:8050', {
        transports: ['websocket'],  // force WebSocket only
        reconnection: true
    });

    socket.on('new_data', function(data) {
        console.log('WS data received', data);
        if(data.frame) document.getElementById('live-image').src = 'data:image/jpeg;base64,' + data.frame;
        document.getElementById('blink-count').innerText = data.blink_count;
        document.getElementById('yawn-count').innerText = data.yawn_count;
        document.getElementById('perclos-score').innerText = data.perclos;
        document.getElementById('drowsiness-status').innerText = data.drowsiness_alert ? 'YES' : 'NO';

        document.getElementById('gaze-score').innerText = data.gaze_score;
        document.getElementById('gaze-distracted').innerText = data.gaze_distracted ? 'YES' : 'NO';

        document.getElementById('emotion-label').innerText = data.emotion;
        document.getElementById('emotion-prob').innerText = data.emotion_prob;

        document.getElementById('phone-status').innerText = data.lab.includes('phone') ? 'Detected' : 'No';
        document.getElementById('smoke-status').innerText = data.lab.includes('smoke') ? 'Detected' : 'No';
        document.getElementById('drink-status').innerText = data.lab.includes('drink') ? 'Detected' : 'No';
        let others = data.lab.filter(x => !['phone','smoke','drink'].includes(x));
        document.getElementById('lab-status').innerText = others.length ? others.join(', ') : 'None';

        document.getElementById('eye-ar').innerText = data.eye_ar;
        document.getElementById('mouth-ar').innerText = data.mar;

        // Heart rate trend
        if(data.bpm_history) {
            let fig = {
                data: [{y: data.bpm_history, type:'scatter', mode:'lines+markers'}],
                layout: {margin:{l:20,r:20,t:20,b:20}, yaxis:{title:"BPM"}, xaxis:{title:"Frame"}, height:230}
            };
            Plotly.react('hr-trend', fig.data, fig.layout);
        }

        // Action report
        if(data.last_action) {
            let a = data.last_action;
            document.getElementById('action-report').innerText =
                `LoA: ${a.LoA||'--'}, Action: ${a.action||'--'}, Level: ${a.level||'--'}, Message: ${a.message||'--'}`;
        }

        document.getElementById('update-timestamp').innerText = data.timestamp;
    });
    socket.on('connect', () => { console.log('WS connected'); });
    socket.on('disconnect', (reason) => { console.log('WS disconnected', reason); });
    socket.on('reconnect', (attempt) => { console.log('WS reconnected', attempt); });

})