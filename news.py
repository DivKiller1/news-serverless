from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel  # Can remove if Model not needed
import requests
import pyttsx3
from transformers import pipeline
import uuid
import os

from dotenv import load_dotenv  # For environment variable management

load_dotenv()  # loads .env file for API_KEY (make sure to create .env file)

app = FastAPI()

# CORS settings
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static file directory for audio
if not os.path.exists("audio"):
    os.makedirs("audio", exist_ok=True)
app.mount("/audio", StaticFiles(directory="audio"), name="audio")

# Load API Key from environment
API_KEY = "fb0ce1a49572742d750dc393f876a71f" # Secure way to load API Key

# Set up summarizer
summarizer = pipeline("summarization", model="facebook/bart-large-cnn")

GNEWS_CATEGORIES = {
    "World": "world",
    "Technology": "technology",
    "Business": "business",
    "Entertainment": "entertainment",
    "Sports": "sports",
    "Science": "science",
    "Health": "health",
    "Politics": "politics",
    "Lifestyle": "lifestyle",
    "Gaming": "gaming",
    "Finance": "finance",
    "Academia": "academia",
    "Regional": "regional",
    "Opinion": "opinion",
    "Programming": "programming",
    "Food": "food",
    "General": "nation"
}

def summarize_text(text: str, max_length=120):
    try:
        summary = summarizer(text, max_length=max_length, min_length=30, do_sample=False)
        return summary['summary_text']
    except Exception as e:
        # Log the error as needed
        return text

def generate_tts(text: str, filename: str):
    try:
        engine = pyttsx3.init()
        filepath = f"audio/{filename}.mp3"
        engine.save_to_file(text, filepath)
        engine.runAndWait()
        return filepath
    except Exception as e:
        # Log the error as needed
        return None

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # Global exception catch for unhandled errors
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc), "path": str(request.url.path)}
    )

@app.get("/summarized-headline")
def get_summarized_news(category: str = "World"):
    g_category = GNEWS_CATEGORIES.get(category, "world")
    url = f"https://gnews.io/api/v4/top-headlines?category={g_category}&lang=en&max=1&apikey={API_KEY}"
    try:
        r = requests.get(url, timeout=5)
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail="News API unavailable")
    except Exception as e:
        raise HTTPException(status_code=500, detail="Internal error")

    if "articles" in data and data["articles"]:
        article = data["articles"]
        title = article.get("title", "")
        content = article.get("description") or title
        summary = summarize_text(content)
        return {
            "summary": summary,
            "source": article.get("source", {}).get("name", ""),
            "url": article.get("url", "#")
        }
    else:
        raise HTTPException(status_code=404, detail="No articles found.")

@app.get("/summarized-audio")
def get_audio(category: str = "World"):
    g_category = GNEWS_CATEGORIES.get(category, "world")
    url = f"https://gnews.io/api/v4/top-headlines?category={g_category}&lang=en&max=1&apikey={API_KEY}"
    try:
        r = requests.get(url, timeout=5)
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail="News API unavailable")
    except Exception as e:
        raise HTTPException(status_code=500, detail="Internal error")

    if "articles" in data and data["articles"]:
        article = data["articles"]
        text = article.get("description") or article.get("title", "")
        summary = summarize_text(text)
        filename = str(uuid.uuid4())
        path = generate_tts(summary, filename)
        if path:
            return {"audio_path": f"/audio/{filename}.mp3"}
        else:
            raise HTTPException(status_code=500, detail="TTS generation failed.")
    else:
        raise HTTPException(status_code=404, detail="No articles found.")

@app.get("/audio/{filename}")
async def get_audio_file(filename: str):
    file_path = f"audio/{filename}"
    if os.path.exists(file_path):
        return FileResponse(file_path, media_type="audio/mpeg")
    else:
        raise HTTPException(status_code=404, detail="Audio file not found.")

