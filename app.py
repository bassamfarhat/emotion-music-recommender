from flask import Flask, render_template, request, jsonify, session
import cv2
import base64
import numpy as np
from deepface import DeepFace
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials
import os
from io import BytesIO
from PIL import Image
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
import sqlite3
from datetime import datetime, timedelta
import uuid
import json
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
# Keep secrets outside source control. Set FLASK_SECRET_KEY in the environment.
app.secret_key = os.environ["FLASK_SECRET_KEY"]
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)
app.config['SESSION_PERMANENT'] = True

# Database setup
DB_PATH = 'analytics.db'

def init_db():
    """Initialize the database"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            emotion TEXT NOT NULL,
            detection_method TEXT NOT NULL,
            scores TEXT
        )
    ''')
    
    conn.commit()
    conn.close()

def log_detection(session_id, emotion, detection_method, scores):
    """Log an emotion detection to the database"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    scores_str = json.dumps(scores)
    
    cursor.execute('''
        INSERT INTO detections (session_id, timestamp, emotion, detection_method, scores)
        VALUES (?, ?, ?, ?, ?)
    ''', (session_id, timestamp, emotion, detection_method, scores_str))
    
    conn.commit()
    conn.close()

# Spotify API Configuration - Load from environment variables
SPOTIFY_CLIENT_ID = os.getenv('SPOTIFY_CLIENT_ID')
SPOTIFY_CLIENT_SECRET = os.getenv('SPOTIFY_CLIENT_SECRET')

# Initialize Spotify client
client_credentials_manager = SpotifyClientCredentials(
    client_id=SPOTIFY_CLIENT_ID,
    client_secret=SPOTIFY_CLIENT_SECRET
)
sp = spotipy.Spotify(client_credentials_manager=client_credentials_manager)
print("Spotify API connected successfully!")

# Initialize VADER sentiment analyzer
sentiment_analyzer = SentimentIntensityAnalyzer()

# Emotion to music mood mapping
EMOTION_TO_QUERY = {
    'happy': 'happy upbeat',
    'sad': 'sad melancholic',
    'angry': 'intense aggressive',
    'surprise': 'exciting energetic',
    'fear': 'dark suspenseful',
    'disgust': 'chaotic experimental',
    'neutral': 'chill relaxing'
}

@app.route('/')
def index():
    if 'session_id' not in session:
        session['session_id'] = str(uuid.uuid4())
        session.permanent = True
    return render_template('index.html')

def sentiment_to_emotion(sentiment_scores, text=''):
    """Convert VADER sentiment scores to emotion category with keyword detection"""
    text_lower = text.lower()
    
    # Define emotion keywords for more accurate detection
    emotion_keywords = {
        'angry': ['angry', 'furious', 'mad', 'rage', 'pissed', 'annoyed', 'frustrated', 'irritated', 'hate'],
        'fear': ['scared', 'afraid', 'fear', 'terrified', 'anxious', 'worried', 'nervous', 'panic', 'stressed'],
        'sad': ['sad', 'depressed', 'down', 'unhappy', 'miserable', 'lonely', 'crying', 'tears', 'tired', 'exhausted', 'drained', 'hopeless', 'blue', 'gloomy'],
        'happy': ['happy', 'joy', 'excited', 'great', 'amazing', 'wonderful', 'fantastic', 'love', 'awesome', 'cheerful', 'delighted', 'thrilled', 'glad'],
        'surprise': ['surprised', 'shocked', 'amazed', 'astonished', 'wow', 'unexpected'],
        'disgust': ['disgusted', 'gross', 'sick', 'revolting', 'nasty', 'horrible'],
    }
    
    # Check for keyword matches first (more reliable than compound scores alone)
    keyword_matches = {}
    for emotion, keywords in emotion_keywords.items():
        matches = sum(1 for keyword in keywords if keyword in text_lower)
        if matches > 0:
            keyword_matches[emotion] = matches
    
    # If we have clear keyword matches, use the strongest one
    if keyword_matches:
        detected_emotion = max(keyword_matches, key=keyword_matches.get)
        return detected_emotion
    
    # Fallback to VADER compound scores if no keywords match
    compound = sentiment_scores['compound']
    neg = sentiment_scores['neg']
    
    # High positive sentiment
    if compound >= 0.5:
        return 'happy'
    # Moderate positive
    elif compound >= 0.1:
        return 'surprise'
    # Neutral
    elif -0.1 < compound < 0.1:
        return 'neutral'
    # Moderate negative
    elif compound >= -0.5:
        return 'sad'
    # High negative - differentiate between sad and angry
    else:
        if neg > 0.5:
            return 'angry'
        else:
            return 'sad'

@app.route('/analyze_text', methods=['POST'])
def analyze_text():
    try:
        data = request.json
        text = data.get('text', '').strip()
        
        if not text:
            return jsonify({
                'success': False,
                'error': 'Please enter some text'
            }), 400
        
        # Analyze sentiment
        sentiment_scores = sentiment_analyzer.polarity_scores(text)
        
        # Convert to emotion (now with keyword detection)
        detected_emotion = sentiment_to_emotion(sentiment_scores, text)
        
        # Create emotion scores with dominant emotion at 85%
        emotion_scores = {
            'happy': 0,
            'neutral': 0,
            'sad': 0,
            'angry': 0,
            'surprise': 0,
            'fear': 0,
            'disgust': 0
        }
        
        # Set dominant emotion to 85%
        emotion_scores[detected_emotion] = 85
        
        # Distribute remaining 15% based on emotion type
        if detected_emotion in ['sad', 'angry', 'fear']:
            # Negative emotions - spread to related negative emotions
            emotion_scores['sad'] += 5 if detected_emotion != 'sad' else 0
            emotion_scores['angry'] += 3 if detected_emotion != 'angry' else 0
            emotion_scores['fear'] += 2 if detected_emotion != 'fear' else 0
            emotion_scores['neutral'] += 5
        elif detected_emotion in ['happy', 'surprise']:
            # Positive emotions - slight neutral component
            emotion_scores['neutral'] += 10
            emotion_scores['happy'] += 3 if detected_emotion != 'happy' else 0
            emotion_scores['surprise'] += 2 if detected_emotion != 'surprise' else 0
        else:
            # Neutral - small spread to all
            emotion_scores['happy'] += 5
            emotion_scores['sad'] += 5
            emotion_scores['surprise'] += 3
            emotion_scores['angry'] += 2
        
        # Log detection
        session_id = session.get('session_id', 'unknown')
        log_detection(session_id, detected_emotion, 'text', emotion_scores)
        
        # Get Spotify playlists
        playlists = get_spotify_playlists(detected_emotion)
        
        return jsonify({
            'success': True,
            'emotion': detected_emotion,
            'scores': emotion_scores,
            'playlists': playlists,
            'sentiment_details': sentiment_scores
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/detect_emotion', methods=['POST'])
def detect_emotion():
    try:
        # Get image data from request
        data = request.json
        image_data = data['image'].split(',')[1]
        
        # Decode base64 image
        image_bytes = base64.b64decode(image_data)
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        # Save image temporarily
        temp_path = 'static/temp_capture.jpg'
        cv2.imwrite(temp_path, img)
        
        # Detect emotion using DeepFace
        result = DeepFace.analyze(temp_path, actions=['emotion'], enforce_detection=False)
        
        # Get dominant emotion
        if isinstance(result, list):
            result = result[0]
        
        dominant_emotion = result['dominant_emotion']
        emotion_scores = result['emotion']
        
        # Log detection
        session_id = session.get('session_id', 'unknown')
        log_detection(session_id, dominant_emotion, 'camera', emotion_scores)
        
        # Get Spotify playlists for the emotion
        playlists = get_spotify_playlists(dominant_emotion)
        
        return jsonify({
            'success': True,
            'emotion': dominant_emotion,
            'scores': emotion_scores,
            'playlists': playlists
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

def get_spotify_playlists(emotion):
    """Fetch Spotify playlists based on detected emotion"""
    try:
        # Get search query for the emotion
        search_query = EMOTION_TO_QUERY.get(emotion, 'music')
        
        # Search for playlists
        results = sp.search(q=search_query, type='playlist', limit=20)
        
        playlists = []
        for item in results['playlists']['items']:
            try:
                # Filter by follower count (>1000)
                if item and item['tracks']['total'] > 0:
                    # Get playlist details
                    playlist_id = item['id']
                    playlist_info = sp.playlist(playlist_id)
                    
                    # Check follower count
                    follower_count = playlist_info['followers']['total']
                    
                    if follower_count >= 1000:
                        # Get first 5 tracks
                        tracks = []
                        for track_item in playlist_info['tracks']['items'][:5]:
                            if track_item and track_item.get('track'):
                                track = track_item['track']
                                # Handle encoding issues by replacing problematic characters
                                track_name = track.get('name', 'Unknown').encode('ascii', 'ignore').decode('ascii') or 'Unknown'
                                artist_names = ', '.join([artist.get('name', '') for artist in track.get('artists', [])])
                                artist_names = artist_names.encode('ascii', 'ignore').decode('ascii') or 'Unknown Artist'
                                
                                tracks.append({
                                    'name': track_name,
                                    'artist': artist_names,
                                    'duration': track.get('duration_ms', 0)
                                })
                        
                        # Handle playlist name encoding
                        playlist_name = item.get('name', 'Unknown Playlist').encode('ascii', 'ignore').decode('ascii') or 'Playlist'
                        
                        playlists.append({
                            'name': playlist_name,
                            'image': item['images'][0]['url'] if item.get('images') else None,
                            'url': item['external_urls']['spotify'],
                            'followers': follower_count,
                            'tracks': tracks
                        })
                        
                        # Limit to 8 playlists
                        if len(playlists) >= 8:
                            break
            except Exception as inner_e:
                # Skip this playlist if there's an error
                continue
        
        return playlists
        
    except Exception as e:
        print(f"Error fetching Spotify playlists: {e}")
        return []

@app.route('/analytics')
def analytics():
    """Show analytics page with detection history"""
    return render_template('analytics.html')

@app.route('/api/analytics')
def get_analytics():
    """Get analytics data"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get all detections ordered by timestamp
        cursor.execute('''
            SELECT session_id, timestamp, emotion, detection_method, scores
            FROM detections
            ORDER BY timestamp DESC
        ''')
        
        rows = cursor.fetchall()
        conn.close()
        
        detections = []
        for row in rows:
            detections.append({
                'session_id': row[0],
                'timestamp': row[1],
                'emotion': row[2],
                'method': row[3],
                'scores': json.loads(row[4]) if row[4] else {}
            })
        
        return jsonify({
            'success': True,
            'detections': detections
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/analytics/clear', methods=['POST'])
def clear_analytics_endpoint():
    """Clear all analytics data"""
    try:
        clear_analytics_data()
        return jsonify({
            'success': True,
            'message': 'Analytics data cleared successfully'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

def clear_analytics_data():
    """Helper function to clear all analytics data"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM detections')
        conn.commit()
        conn.close()
        print("Analytics data cleared")
    except Exception as e:
        print(f"Error clearing analytics data: {e}")

if __name__ == '__main__':
    # Create static folder if it doesn't exist
    os.makedirs('static', exist_ok=True)
    # Initialize database
    init_db()
    print("Analytics database ready!")
    app.run(debug=True, port=5000)
