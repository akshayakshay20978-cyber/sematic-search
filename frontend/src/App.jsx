 import { useState } from "react";

const API_BASE = "http://localhost:8000";

export default function App() {
  const [domain, setDomain] = useState("education");
  const [ttlHours, setTtlHours] = useState("");
  const [file, setFile] = useState(null);
  const [uploadStatus, setUploadStatus] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(false);

  async function handleUpload(e) {
    e.preventDefault();
    if (!file) return;

    const formData = new FormData();
    formData.append("file", file);
    formData.append("domain", domain);
    if (ttlHours) formData.append("ttl_hours", ttlHours);

    setUploadStatus("Uploading & indexing...");
    const res = await fetch(`${API_BASE}/upload`, {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    setUploadStatus(res.ok ? data.message : data.detail || "Upload failed");
  }

  async function handleAsk(e) {
    e.preventDefault();
    if (!question.trim()) return;

    setLoading(true);
    setAnswer("");
    setSources([]);

    try {
      const res = await fetch(`${API_BASE}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          domain: domain || null,
          top_k: 5,
        }),
      });
      const data = await res.json();
      setAnswer(data.answer || "No answer returned.");
      setSources(data.sources || []);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ maxWidth: 760, margin: "2rem auto", fontFamily: "sans-serif" }}>
      <h2>Domain RAG Knowledge Assistant</h2>

      {/* Domain & Expiry Controls */}
      <div style={{ display: "flex", gap: 12, marginBottom: 16 }}>
        <label>
          Domain:{" "}
          <select value={domain} onChange={(e) => setDomain(e.target.value)}>
            <option value="education">College / School Notes</option>
            <option value="hr_company">Company HR Docs</option>
            <option value="employee_personal">Employee Docs</option>
            <option value="general_docs">PDFs & Images</option>
            <option value="temp_notes">Temporary Info</option>
          </select>
        </label>

        <label>
          Expire after (hours):{" "}
          <input
            type="number"
            min="1"
            placeholder="Never"
            value={ttlHours}
            onChange={(e) => setTtlHours(e.target.value)}
            style={{ width: 90 }}
          />
        </label>
      </div>

      {/* Upload Box */}
      <form onSubmit={handleUpload} style={{ marginBottom: 24 }}>
        <input
          type="file"
          accept=".pdf,.txt,.md,.png,.jpg,.jpeg,.webp"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
        />
        <button type="submit" style={{ marginLeft: 8 }}>Upload & Index</button>
        {uploadStatus && <p>{uploadStatus}</p>}
      </form>

      {/* Ask Box */}
      <form onSubmit={handleAsk} style={{ display: "flex", gap: 8, marginBottom: 16 }}>
        <input
          type="text"
          placeholder="Ask something from this domain..."
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          style={{ flex: 1, padding: 8 }}
        />
        <button type="submit" disabled={loading}>
          {loading ? "Thinking..." : "Ask"}
        </button>
      </form>

      {/* Answer & Sources */}
      {answer && (
        <div style={{ padding: 16, border: "1px solid #ddd", borderRadius: 8 }}>
          <p style={{ whiteSpace: "pre-wrap" }}>{answer}</p>
          {sources.length > 0 && (
            <small>
              Sources:{" "}
              {sources.map((s, i) => `${s.source} (${s.domain})`).join(", ")}
            </small>
          )}
        </div>
      )}
    </div>
  );
}
