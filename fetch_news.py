from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import requests
import pyttsx3
from transformers import pipeline
import uuid
import os

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_KEY = "fb0ce1a49572742d750dc393f876a71f"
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
        return summary[0]['summary_text']
    except:
        return text

def generate_tts(text: str, filename: str):
    engine = pyttsx3.init()
    filepath = f"audio/{filename}.mp3"
    os.makedirs("audio", exist_ok=True)
    engine.save_to_file(text, filepath)
    engine.runAndWait()
    return filepath

@app.get("/summarized-headline")
def get_summarized_news(category: str = "World"):
    g_category = GNEWS_CATEGORIES.get(category, "world")
    url = f"https://gnews.io/api/v4/top-headlines?category={g_category}&lang=en&max=1&apikey={API_KEY}"
    r = requests.get(url)
    data = r.json()

    if "articles" in data and data["articles"]:
        article = data["articles"][0]
        title = article["title"]
        content = article["description"] or title
        summary = summarize_text(content)
        return {
            "summary": summary,
            "source": article["source"]["name"],
            "url": article["url"]
        }
    else:
        return {
            "summary": "No articles found.",
            "source": "",
            "url": "#"
        }

@app.get("/summarized-audio")
def get_audio(category: str = "World"):
    g_category = GNEWS_CATEGORIES.get(category, "world")
    url = f"https://gnews.io/api/v4/top-headlines?category={g_category}&lang=en&max=1&apikey={API_KEY}"
    r = requests.get(url)
    data = r.json()

    if "articles" in data and data["articles"]:
        article = data["articles"][0]
        text = article["description"] or article["title"]
        summary = summarize_text(text)
        filename = str(uuid.uuid4())
        path = generate_tts(summary, filename)
        return {"audio_path": f"/audio/{filename}.mp3"}
    else:
        return {"audio_path": ""}

from fastapi.responses import FileResponse

@app.get("/audio/{filename}")
async def get_audio_file(filename: str):
    return FileResponse(f"audio/{filename}")
