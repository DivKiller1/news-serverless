// Use the deployed API Gateway URL here
const API_URL = "https://24ou04xg49.execute-api.ap-south-1.amazonaws.com/prod";

// Fetch summary for a news category
export async function fetchSummary(category) {
  const res = await fetch(`${API_URL}/summarized-headline?category=${encodeURIComponent(category)}`, {
    headers: { "Accept": "application/json" }
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Failed to fetch summary: ${errText}`);
  }
  return res.json();
}

// Queue audio for a news summary
export async function queueAudio(category) {
  const res = await fetch(`${API_URL}/summarized-audio?category=${encodeURIComponent(category)}`, {
    method: "GET",
    headers: { "Accept": "application/json" }
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Failed to queue audio: ${errText}`);
  }
  return res.json();
}

// Get audio info by filename
export async function getAudioInfo(filename) {
  const res = await fetch(`${API_URL}/audio-info/${encodeURIComponent(filename)}`, {
    headers: { "Accept": "application/json" }
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Failed to get audio info: ${errText}`);
  }
  return res.json();
}
