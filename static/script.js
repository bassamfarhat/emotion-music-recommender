// Get DOM elements
const video = document.getElementById('video');
const canvas = document.getElementById('canvas');
const captureBtn = document.getElementById('capture-btn');
const tryAgainBtn = document.getElementById('try-again-btn');
const loading = document.getElementById('loading');
const results = document.getElementById('results');
const error = document.getElementById('error');
const emotionName = document.getElementById('emotion-name');
const emotionScores = document.getElementById('emotion-scores');
const playlistsContainer = document.getElementById('playlists-container');
const cameraTip = document.querySelector('.camera-tip');

// Mode toggle elements
const cameraModeBtn = document.getElementById('camera-mode-btn');
const textModeBtn = document.getElementById('text-mode-btn');
const cameraMode = document.getElementById('camera-mode');
const textMode = document.getElementById('text-mode');
const moodText = document.getElementById('mood-text');
const analyzeBtn = document.getElementById('analyze-btn');

// Emotion to emoji mapping
const emotionEmojis = {
    'happy': '😊',
    'sad': '😢',
    'angry': '😠',
    'surprise': '😮',
    'fear': '😨',
    'disgust': '🤢',
    'neutral': '😐'
};

// Store camera stream
let cameraStream = null;

// Mode toggle functionality
if (cameraModeBtn && textModeBtn && cameraMode && textMode) {
    cameraModeBtn.addEventListener('click', () => {
        cameraModeBtn.classList.add('active');
        textModeBtn.classList.remove('active');
        cameraMode.style.display = 'flex';
        textMode.style.display = 'none';
        results.style.display = 'none';
        error.style.display = 'none';
        // Start camera when switching to camera mode
        if (!cameraStream) {
            initCamera();
        }
    });

    textModeBtn.addEventListener('click', () => {
        textModeBtn.classList.add('active');
        cameraModeBtn.classList.remove('active');
        textMode.style.display = 'flex';
        cameraMode.style.display = 'none';
        results.style.display = 'none';
        error.style.display = 'none';
        // Stop camera when switching to text mode
        stopCamera();
    });
}

// Initialize webcam
async function initCamera() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ 
            video: { width: 640, height: 480 } 
        });
        video.srcObject = stream;
        cameraStream = stream;
    } catch (err) {
        showError('Unable to access camera. Please ensure camera permissions are granted.');
        console.error('Camera error:', err);
    }
}

// Stop camera
function stopCamera() {
    if (cameraStream) {
        cameraStream.getTracks().forEach(track => track.stop());
        video.srcObject = null;
        cameraStream = null;
    }
}

// Capture photo and detect emotion
captureBtn.addEventListener('click', async () => {
    try {
        // Hide previous results and errors
        results.style.display = 'none';
        error.style.display = 'none';
        
        // Capture image from video
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        const context = canvas.getContext('2d');
        context.drawImage(video, 0, 0);
        
        // Hide video and capture button, show captured image and try again button
        video.style.display = 'none';
        captureBtn.style.display = 'none';
        cameraTip.style.display = 'none';
        canvas.style.display = 'block';
        tryAgainBtn.style.display = 'block';
        
        // Show loading
        loading.style.display = 'block';
        
        // Convert to base64
        const imageData = canvas.toDataURL('image/jpeg');
        
        // Send to backend
        const response = await fetch('/detect_emotion', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ image: imageData })
        });
        
        const data = await response.json();
        
        loading.style.display = 'none';
        
        if (data.success) {
            displayResults(data);
        } else {
            showError(data.error || 'An error occurred while detecting emotion.');
        }
        
    } catch (err) {
        loading.style.display = 'none';
        showError('Failed to process image. Please try again.');
        console.error('Capture error:', err);
    }
});

// Analyze text mood
analyzeBtn.addEventListener('click', async () => {
    try {
        const text = moodText.value.trim();
        
        if (!text) {
            showError('Please enter some text describing your mood');
            return;
        }
        
        // Hide previous results and errors
        results.style.display = 'none';
        error.style.display = 'none';
        
        // Show loading
        loading.style.display = 'block';
        
        // Send to backend
        const response = await fetch('/analyze_text', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ text: text })
        });
        
        const data = await response.json();
        
        loading.style.display = 'none';
        
        if (data.success) {
            displayResults(data);
        } else {
            showError(data.error || 'An error occurred while analyzing your mood.');
        }
        
    } catch (err) {
        loading.style.display = 'none';
        showError('Failed to analyze text. Please try again.');
        console.error('Text analysis error:', err);
    }
});

// Display results
function displayResults(data) {
    // Set emotion name with emoji and capitalize
    const emoji = emotionEmojis[data.emotion] || '😊';
    const capitalizedEmotion = data.emotion.charAt(0).toUpperCase() + data.emotion.slice(1);
    emotionName.textContent = `${emoji} ${capitalizedEmotion}`;
    
    // Display emotion scores
    emotionScores.innerHTML = '';
    for (const [emotion, score] of Object.entries(data.scores)) {
        const scoreDiv = document.createElement('div');
        scoreDiv.className = 'emotion-score';
        const emoji = emotionEmojis[emotion] || '';
        const capitalizedEmotion = emotion.charAt(0).toUpperCase() + emotion.slice(1);
        scoreDiv.textContent = `${emoji} ${capitalizedEmotion}: ${score.toFixed(1)}%`;
        emotionScores.appendChild(scoreDiv);
    }
    
    // Display playlists
    playlistsContainer.innerHTML = '';
    
    if (data.playlists.length === 0) {
        playlistsContainer.innerHTML = '<p style="text-align: center; color: #666;">No playlists found. Please configure Spotify API credentials.</p>';
    } else {
        data.playlists.forEach(playlist => {
            const card = createPlaylistCard(playlist);
            playlistsContainer.appendChild(card);
        });
    }
    
    // Show results
    results.style.display = 'block';
}

// Create playlist card
function createPlaylistCard(playlist) {
    const card = document.createElement('div');
    card.className = 'playlist-card';
    
    // Create tracks HTML
    let tracksHTML = '';
    playlist.tracks.forEach(track => {
        tracksHTML += `
            <div class="track-item">
                <div class="track-name">${track.name}</div>
                <div class="track-artist">${track.artist}</div>
            </div>
        `;
    });
    
    card.innerHTML = `
        ${playlist.image ? `<img src="${playlist.image}" alt="${playlist.name}" class="playlist-image">` : ''}
        <div class="playlist-info">
            <div class="playlist-name">${playlist.name}</div>
            <div class="playlist-followers">${formatFollowers(playlist.followers)} followers</div>
            <div class="tracks-list">
                <h4>Top 5 Tracks:</h4>
                ${tracksHTML}
            </div>
            <a href="${playlist.url}" target="_blank" class="playlist-link">Open in Spotify</a>
        </div>
    `;
    
    return card;
}

// Format follower count
function formatFollowers(count) {
    if (count >= 1000000) {
        return (count / 1000000).toFixed(1) + 'M';
    } else if (count >= 1000) {
        return (count / 1000).toFixed(1) + 'K';
    }
    return count;
}

// Show error message
function showError(message) {
    error.textContent = message;
    error.style.display = 'block';
}

// Try again button
tryAgainBtn.addEventListener('click', () => {
    results.style.display = 'none';
    error.style.display = 'none';
    // Show video feed and capture button again, hide captured image and try again button
    canvas.style.display = 'none';
    tryAgainBtn.style.display = 'none';
    video.style.display = 'block';
    cameraTip.style.display = 'block';
    captureBtn.style.display = 'block';
});

// Don't initialize camera on page load - wait for user to click Camera button
