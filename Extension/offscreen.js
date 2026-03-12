let sessionId = null;
const BACKEND_URL = "http://localhost:8000/meetings/extension-upload";

let tabStream = null;
let micStream = null;
let mixStream = null;
let audioContext = null;

let recorder = null;
let chunks = [];

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.target !== 'offscreen') return false;

    if (message.type === 'START_RECORDING') {
        sessionId = message.sessionId;

        // Call async startCapture without awaiting it here
        startCapture(message.streamId)
            .then(() => sendResponse({ success: true }))
            .catch(err => sendResponse({ error: err.message }));

        return true;
    }
    else if (message.type === 'STOP_RECORDING') {
        // Stop recording natively returns a promise because it depends on the upload fetch to finish
        stopCapture()
            .then(meetingId => sendResponse({ success: true, meetingId }))
            .catch(err => sendResponse({ error: err.message }));
        
        return true; // asynchronous response
    }
});


async function startCapture(streamId) {
    if (tabStream) {
        throw new Error('Already capturing in offscreen document.');
    }

    // 1. Capture Tab Audio & Video
    tabStream = await navigator.mediaDevices.getUserMedia({
        audio: {
            mandatory: {
                chromeMediaSource: 'tab',
                chromeMediaSourceId: streamId
            }
        },
        video: {
            mandatory: {
                chromeMediaSource: 'tab',
                chromeMediaSourceId: streamId,
                minWidth: 1280,
                maxWidth: 1920,
                minHeight: 720,
                maxHeight: 1080
            }
        }
    });

    // 2. Capture Local Microphone
    try {
        micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
        console.warn("Could not get microphone access (make sure permissions are granted):", e);
    }

    // 3. Multiplex Tab Audio and Mic Audio into a single track using Web Audio API
    mixStream = new MediaStream();
    
    // Add the video track directly from the tab stream
    tabStream.getVideoTracks().forEach(track => mixStream.addTrack(track));

    try {
        audioContext = new AudioContext();
        const destination = audioContext.createMediaStreamDestination();

        // Connect Tab Audio
        if (tabStream.getAudioTracks().length > 0) {
            const tabSource = audioContext.createMediaStreamSource(new MediaStream([tabStream.getAudioTracks()[0]]));
            tabSource.connect(destination);
        }

        // Connect Mic Audio
        if (micStream && micStream.getAudioTracks().length > 0) {
            const micSource = audioContext.createMediaStreamSource(new MediaStream([micStream.getAudioTracks()[0]]));
            micSource.connect(destination);
        }

        // Add the multiplexed audio track to the final recording stream
        if (destination.stream.getAudioTracks().length > 0) {
            mixStream.addTrack(destination.stream.getAudioTracks()[0]);
        }
    } catch (e) {
        console.error("Error multiplexing audio:", e);
        // Fallback to just tab audio if Web Audio API fails
        if (tabStream.getAudioTracks().length > 0) {
            mixStream.addTrack(tabStream.getAudioTracks()[0]);
        }
    }

    chunks = [];
    recorder = new MediaRecorder(mixStream, {
        mimeType: 'video/webm; codecs=vp8,opus'
    });

    recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.push(e.data);
    };

    recorder.start(1000); // Collect data every 1 second (keeps memory stable)
}

function stopCapture() {
    return new Promise((resolve, reject) => {
        if (!recorder || recorder.state === 'inactive') {
            resolve(null);
            return;
        }

        recorder.onstop = async () => {
            const blob = new Blob(chunks, { type: 'video/webm; codecs=vp8,opus' });
            
            // Release hardware streams
            [tabStream, micStream, mixStream].forEach(stream => {
                if (stream) {
                    stream.getTracks().forEach(track => {
                        try { track.stop(); } catch (e) { }
                    });
                }
            });
            tabStream = null;
            micStream = null;
            mixStream = null;
            
            if (audioContext) {
                try { audioContext.close(); } catch(e) {}
                audioContext = null;
            }
            
            try {
                // Send the massive complete video blob to the backend 
                const meetingId = await sendVideoToBackend(blob);
                resolve(meetingId);
            } catch (err) {
                reject(err);
            } finally {
                sessionId = null;
                // Force offscreen to close to release lock fully
                setTimeout(() => {
                    try { window.close(); } catch (e) { }
                }, 100);
            }
        };

        try { 
            recorder.stop(); 
        } catch (e) { 
            reject(e);
        }
    });
}

async function sendVideoToBackend(blob) {
    if (!sessionId) return null;

    const formData = new FormData();
    const fileName = "Live_Meeting_" + new Date().toLocaleDateString().replace(/\//g, "-").replace(/\./g, "-") + ".webm";
    formData.append('file', blob, fileName);

    const response = await fetch(BACKEND_URL, {
        method: 'POST',
        body: formData
    });

    if (!response.ok) {
        const errText = await response.text();
        throw new Error('Backend returned error ' + response.status + ': ' + errText);
    }

    const data = await response.json();
    return data.meeting_id;
}
