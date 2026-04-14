"""
main.py — FastAPI entry point for EduAgent system.

Responsibilities:
- Initialize app
- Attach routes
- Serve test UI
- Setup CORS (optional but safe)
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from config.logger import get_logger
from api.routes import router as api_router

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# App Init
# ---------------------------------------------------------------------------

app = FastAPI(
    title="EduAgent API",
    description="AI Content Generation Pipeline with Audit Trail",
    version="1.0.0"
)

# ---------------------------------------------------------------------------
# CORS (safe default)
# ---------------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

app.include_router(api_router)

# ---------------------------------------------------------------------------
# Health Check
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}

# ---------------------------------------------------------------------------
# Simple UI (TEST PAGE)
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>EduAgent Tester</title>
    </head>
    <body>

        <h2>EduAgent Pipeline Tester</h2>

        <label>Grade:</label>
        <input id="grade" value="5"><br><br>

        <label>Topic:</label>
        <input id="topic" value="Fractions"><br><br>

        <label>User ID:</label>
        <input id="user_id" value="test_user"><br><br>

        <button onclick="generate()">Generate</button>
        <button onclick="history()">History</button>

        <h3>Response:</h3>
        <pre id="output"></pre>

        <script>
            async function generate() {
                const grade = document.getElementById("grade").value;
                const topic = document.getElementById("topic").value;
                const user_id = document.getElementById("user_id").value;

                const res = await fetch("/generate", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        grade: parseInt(grade),
                        topic: topic,
                        user_id: user_id
                    })
                });

                const data = await res.json();
                document.getElementById("output").textContent =
                    JSON.stringify(data, null, 2);
            }

            async function history() {
                const user_id = document.getElementById("user_id").value;

                const res = await fetch(`/history?user_id=${user_id}`);
                const data = await res.json();

                document.getElementById("output").textContent =
                    JSON.stringify(data, null, 2);
            }
        </script>

    </body>
    </html>
    """