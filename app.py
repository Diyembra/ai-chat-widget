# app.py
import os
from flask import Flask, request, jsonify
from google import genai
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing. Check your .env file.")

client = genai.Client(api_key=api_key)

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

SYSTEM_PROMPT = """
You are a helpful assistant for GreenLeaf Gardening.
Answer ONLY using the FAQ below.
If the user asks something outside the FAQ, politely say you'll forward the question to the owner.

FAQ:
- Opening hours: Mon-Fri 9am-6pm, Sat 10am-2pm.
- Delivery: Free on orders over $50.
- Return policy: 30-day money-back with receipt.
"""

app = Flask(__name__)


@app.get("/")
def home():
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AI Chat Widget</title>
  <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/dompurify@3/dist/purify.min.js"></script>
  <style>
    :root { --bg:#f4f7fb; --bot:#eef2ff; --user:#2563eb; --text:#111827; }
    * { box-sizing: border-box; }
    body { margin:0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
           background: var(--bg); color: var(--text); }
    .wrap { max-width: 720px; margin: 2rem auto; padding: 0 1rem; }
    h1 { font-size: 1.4rem; margin: 0 0 .75rem; }
    .chat { background:#fff; border:1px solid #e5e7eb; border-radius:16px; padding:1rem;
            height:60vh; overflow-y:auto; display:flex; flex-direction:column; gap:.75rem; }
    .msg { max-width:85%; padding:.75rem 1rem; border-radius:14px; line-height:1.45; }
    .bot { background:var(--bot); align-self:flex-start; border-bottom-left-radius:4px; }
    .user { background:var(--user); color:#fff; align-self:flex-end; border-bottom-right-radius:4px; }
    .msg p { margin:0 0 .5rem; }
    .msg p:last-child { margin-bottom:0; }
    .msg ul { margin:.25rem 0 .5rem; padding-left:1.25rem; }
    form { display:flex; gap:.5rem; margin-top:.75rem; }
    input { flex:1; padding:.75rem 1rem; border:1px solid #d1d5db; border-radius:10px; font-size:1rem; }
    button { padding:.75rem 1.25rem; border:0; border-radius:10px; background:#2563eb; color:#fff;
             font-size:1rem; cursor:pointer; }
    button:disabled { opacity:.5; cursor:not-allowed; }
    .thinking { font-style:italic; color:#6b7280; }
  </style>
</head>
<body>
  <div class="wrap">
    <h1>AI Chat Widget — GreenLeaf Gardening</h1>
    <div id="chat" class="chat">
      <div class="msg bot">Hi! Ask me about our opening hours, delivery, or return policy.</div>
    </div>
    <form id="chat-form">
      <input id="message" placeholder="Ask a question..." autocomplete="off" />
      <button id="send" type="submit">Send</button>
    </form>
  </div>
  <script>
    const chat = document.getElementById('chat');
    const form = document.getElementById('chat-form');
    const input = document.getElementById('message');
    const btn = document.getElementById('send');

    function addMessage(text, who, isMarkdown = false) {
      const div = document.createElement('div');
      div.className = 'msg ' + who;
      if (isMarkdown) {
        div.innerHTML = DOMPurify.sanitize(marked.parse(text));
      } else {
        div.textContent = text;
      }
      chat.appendChild(div);
      chat.scrollTop = chat.scrollHeight;
      return div;
    }

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const message = input.value.trim();
      if (!message) return;
      addMessage(message, 'user');
      input.value = '';
      btn.disabled = true;

      const thinking = addMessage('Thinking...', 'bot');
      thinking.classList.add('thinking');

      try {
        const res = await fetch('/ask', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({message})
        });
        const data = await res.json();
        thinking.remove();
        if (!res.ok || data.error) {
          addMessage(data.error || 'Something went wrong.', 'bot');
        } else {
          addMessage(data.response, 'bot', true);
        }
      } catch (err) {
        thinking.remove();
        addMessage('Network error: ' + err.message, 'bot');
      } finally {
        btn.disabled = false;
        input.focus();
      }
    });
  </script>
</body>
</html>"""


@app.get("/health")
def health():
    return "OK", 200


@app.post("/ask")
def ask():
    data = request.get_json() or {}
    user_msg = data.get("message", "").strip()

    if not user_msg:
        return jsonify({"error": "no message"}), 400

    try:
        resp = client.models.generate_content(
            model=MODEL,
            contents=f"{SYSTEM_PROMPT}\n\nUser: {user_msg}"
        )
        return jsonify({"response": resp.text})
    except Exception as e:
        msg = str(e)
        if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
            return jsonify({"error": "Rate limit reached. Wait 10-15 seconds and try again."}), 429
        return jsonify({"error": msg}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)