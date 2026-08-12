from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
import requests
import uuid
import os
import boto3
import json
from dotenv import load_dotenv
from mangum import Mangum


load_dotenv()  # loads .env file for local dev

app = FastAPI()
handler = Mangum(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Only create 'audio' directory locally, not in Lambda
if os.getenv("AWS_LAMBDA_FUNCTION_NAME") is None:
    if not os.path.exists("audio"):
        os.makedirs("audio", exist_ok=True)
    app.mount("/audio", StaticFiles(directory="audio"), name="audio")

# Explicit API key override for testing or fallback
API_KEY = os.getenv("GNEWS_API_KEY")

S3_BUCKET = os.getenv("S3_BUCKET_NAME")
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
SQS_QUEUE_URL = os.getenv("SQS_QUEUE_URL")
DYNAMODB_TABLE_NAME = os.getenv("DYNAMODB_TABLE_NAME")

required_env = [API_KEY, S3_BUCKET, SQS_QUEUE_URL, DYNAMODB_TABLE_NAME]
if not all(required_env):
    raise Exception("Required environment variables missing: " + str([
        k for k, v in zip(['API_KEY', 'S3_BUCKET_NAME', 'SQS_QUEUE_URL', 'DYNAMODB_TABLE_NAME'], required_env) if not v
    ]))

sqs_client = boto3.client('sqs', region_name=AWS_REGION)
dynamodb_client = boto3.client('dynamodb', region_name=AWS_REGION)

try:
    import torch
    from transformers import pipeline
    cache_dir = os.getenv("TRANSFORMERS_CACHE", "/tmp/huggingface_cache")
    summarizer = pipeline("summarization", model="facebook/bart-large-cnn", cache_dir=cache_dir)
    summarization_enabled = True
except ImportError:
    summarization_enabled = False

GNEWS_CATEGORIES = {
    "World": "world", "Technology": "technology", "Business": "business",
    "Entertainment": "entertainment", "Sports": "sports", "Science": "science",
    "Health": "health", "Politics": "politics", "Lifestyle": "lifestyle",
    "Gaming": "gaming", "Finance": "finance", "Academia": "academia",
    "Regional": "regional", "Opinion": "opinion", "Programming": "programming",
    "Food": "food", "General": "nation"
}

def summarize_text(text: str, max_length=120):
    if not summarization_enabled:
        return text
    try:
        summary = summarizer(text, max_length=max_length, min_length=30, do_sample=False)
        return summary[0]['summary_text']
    except Exception:
        return text

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": str(exc), "path": str(request.url.path)})

@app.get("/summarized-headline")
def get_summarized_news(category: str = "World"):
    g_category = GNEWS_CATEGORIES.get(category, "world")
    url = f"https://gnews.io/api/v4/top-headlines?category={g_category}&lang=en&max=1&apikey={API_KEY}"
    try:
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail=f"News API unavailable: {str(e)}")
    articles = data.get("articles", [])
    if articles:
        article = articles[0]
        content = article.get("description") or article.get("title", "")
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
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=503, detail=f"News API unavailable: {str(e)}")
    articles = data.get("articles", [])
    if not articles:
        raise HTTPException(status_code=404, detail="No articles found.")
    article = articles[0]
    text = article.get("description") or article.get("title", "")
    summary = summarize_text(text)
    filename = f"{uuid.uuid4()}.mp3"
    message_body = json.dumps({"text": summary, "filename": filename})
    try:
        sqs_client.send_message(QueueUrl=SQS_QUEUE_URL, MessageBody=message_body)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to enqueue audio generation: {str(e)}")
    return {"message": "Audio generation queued", "filename": filename}

@app.get("/audio-info/{filename}")
def get_audio_info(filename: str):
    try:
        response = dynamodb_client.get_item(
            TableName=DYNAMODB_TABLE_NAME,
            Key={"filename": {"S": filename}}
        )
        item = response.get('Item')
        if not item:
            raise HTTPException(status_code=404, detail="Audio metadata not found")
        return {
            "filename": item['filename']['S'],
            "summary": item['summary']['S'],
            "audio_url": item['s3_url']['S']
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching audio info: {str(e)}")
