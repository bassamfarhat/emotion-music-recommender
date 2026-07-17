# Emotion-Based Music Recommender

A Flask application that combines facial-expression analysis and text sentiment with Spotify playlist discovery.

## Features

- Camera mode for facial emotion analysis
- Text mode using VADER sentiment and emotion keywords
- Seven emotion categories: happy, sad, angry, surprised, fear, disgust, and neutral
- Spotify playlist and track recommendations for the detected mood
- SQLite-backed analytics dashboard with session history
- Responsive interface with a Spotify-inspired visual design

## Stack

Python, Flask, DeepFace, OpenCV, TensorFlow, VADER Sentiment, Spotipy, SQLite, HTML, CSS, and JavaScript.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:FLASK_SECRET_KEY = "generate-a-local-random-value"
$env:SPOTIFY_CLIENT_ID = "your-client-id"
$env:SPOTIFY_CLIENT_SECRET = "your-client-secret"
python app.py
```

Never commit the three environment variables. Create your Spotify credentials in the Spotify developer dashboard and keep them local.

## Flow

```text
camera or text -> emotion classification -> Spotify search -> playlist/track cards
                                  |
                              SQLite analytics
```

The included `demo/` folder contains a short walkthrough video.
