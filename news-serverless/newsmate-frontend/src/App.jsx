import React, { useState } from "react";
import { fetchSummary, queueAudio, getAudioInfo } from "./api";

function App() {
  const [category, setCategory] = useState("World");
  const [summary, setSummary] = useState(null);
  const [summaryError, setSummaryError] = useState("");
  const [audioQueued, setAudioQueued] = useState(null);
  const [audioInfo, setAudioInfo] = useState(null);
  const [audioError, setAudioError] = useState("");

  const categories = [
    "World", "Technology", "Business", "Entertainment", "Sports", "Science",
    "Health", "Politics", "Lifestyle", "Gaming", "Finance", "Academia",
    "Regional", "Opinion", "Programming", "Food", "General"
  ];

  // Fetch summary for selected category
  const handleFetchSummary = async () => {
    setSummaryError("");
    setSummary(null);
    try {
      const data = await fetchSummary(category);
      setSummary(data);
    } catch (err) {
      setSummaryError("Error fetching summary: " + err.message);
    }
  };

  // Queue audio for summary
  const handleQueueAudio = async () => {
    setAudioError("");
    setAudioQueued(null);
    try {
      const audio = await queueAudio(category);
      setAudioQueued(audio);
    } catch (err) {
      setAudioError("Error requesting audio: " + err.message);
    }
  };

  // Get audio info by filename after queuing
  const handleFetchAudioInfo = async () => {
    if (!audioQueued || !audioQueued.filename) return;
    setAudioInfo(null);
    setAudioError("");
    try {
      const info = await getAudioInfo(audioQueued.filename);
      setAudioInfo(info);
    } catch (err) {
      setAudioError("Error fetching audio info: " + err.message);
    }
  };

  return (
    <div style={{ maxWidth: "600px", margin: "auto", padding: "2em" }}>
      <h1>NEWSMATE</h1>
      <div>
        <label htmlFor="category-selector">Select Category:</label>
        <select
          id="category-selector"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          style={{ margin: "1em" }}
        >
          {categories.map((cat) => (
            <option key={cat} value={cat}>
              {cat}
            </option>
          ))}
        </select>
        <button onClick={handleFetchSummary} style={{ margin: "0.5em" }}>Get Summary</button>
        <button onClick={handleQueueAudio} style={{ margin: "0.5em" }}>Generate Audio</button>
      </div>
      {summaryError && <div style={{ color: "red" }}>{summaryError}</div>}
      {summary && (
        <div style={{ margin: "1em 0", padding: "1em", border: "1px solid #ccc" }}>
          <h2>Summary</h2>
          <p>{summary.summary}</p>
          <span>
            Source: <a href={summary.url} target="_blank" rel="noopener noreferrer">{summary.source}</a>
          </span>
        </div>
      )}
      {audioError && <div style={{ color: "red" }}>{audioError}</div>}
      {audioQueued && (
        <div>
          <div>
            <strong>Audio Queued:</strong> {audioQueued.filename}
          </div>
          <button onClick={handleFetchAudioInfo} style={{ marginTop: "0.5em" }}>Get Audio Info</button>
        </div>
      )}
      {audioInfo && (
        <div style={{ margin: "1em 0", padding: "1em", border: "1px solid #ccc" }}>
          <h3>Audio File Ready</h3>
          <div><strong>Summary:</strong> {audioInfo.summary}</div>
          <audio controls src={audioInfo.audio_url} style={{ width: "100%" }} />
          <div>
            <a href={audioInfo.audio_url} target="_blank" rel="noopener noreferrer">
              Download Audio
            </a>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
