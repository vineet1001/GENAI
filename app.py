import os
import io
import json
import logging
import hashlib
from flask import Flask, request, jsonify, render_template_string
from google import genai
from google.genai import types 
from pypdf import PdfReader
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
ALLOWED_EXTENSIONS = {'txt', 'pdf'}

# Global feedback history
feedback_history = {
    "rating": None,
    "comment": None
}

def get_gemini_client():
    api_key = os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        return None
    try:
        return genai.Client(api_key=api_key)
    except Exception as e:
        logger.error(f"Client init error: {e}")
        return None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text_from_pdf(pdf_file) -> str:
    try:
        pdf_file.seek(0)
        reader = PdfReader(io.BytesIO(pdf_file.read()))
        text = ""
        for page in reader.pages:
            extracted = page.extract_text()
            if extracted:
                text += extracted + "\n"
        return text
    except Exception as e:
        logger.error(f"PDF extraction error: {e}")
        return None

# --- CORRECTED INDEX ROUTE ---
@app.route('/', methods=['GET'])
def index():
    # Retrieve the last rating for display
    last_rating = feedback_history.get("rating") or "N/A"
    
    # Define the HTML inside the function scope
    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>DLT | Dynamic Learning Tool</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600&display=swap" rel="stylesheet">
        <style>
            body {{ font-family: 'Inter', sans-serif; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; }}
            .glass {{ background: rgba(255, 255, 255, 0.95); backdrop-filter: blur(10px); border-radius: 20px; box-shadow: 0 8px 32px rgba(0,0,0,0.1); }}
            .loader {{ border-top-color: #764ba2; animation: spinner 1.5s linear infinite; }}
            @keyframes spinner {{ 0% {{ transform: rotate(0deg); }} 100% {{ transform: rotate(360deg); }} }}
        </style>
    </head>
    <body class="p-4 md:p-10 text-gray-800">
        <div class="max-w-3xl mx-auto glass p-8 text-center">
            <header class="mb-10">
                <h1 class="text-4xl font-bold text-indigo-700 mb-2">Dynamic Learning Tool</h1>
                <p class="text-gray-500">Transform documents into deep-reasoning challenges</p>
                <div class="mt-4 inline-block bg-indigo-100 text-indigo-700 px-4 py-1 rounded-full text-sm font-semibold">
                    Last Global Rating: {last_rating} / 5
                </div>
            </header>

            <section class="mb-8 border-b pb-8">
                <form id="upload-form" class="flex flex-col gap-4">
                    <label class="block text-sm font-medium text-gray-700">Upload PDF or Text Document</label>
                    <input type="file" name="file" accept=".pdf,.txt" required 
                           class="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100">
                    <button type="submit" class="w-full bg-indigo-600 text-white py-3 rounded-xl font-bold hover:bg-indigo-700 transition shadow-lg">
                        Analyze Document
                    </button>
                </form>
            </section>

            <div id="loading" class="hidden flex flex-col items-center my-10">
                <div class="loader rounded-full border-4 border-t-4 border-gray-200 h-12 w-12 mb-4"></div>
                <p class="text-indigo-600 font-medium">Gemini is analyzing context...</p>
            </div>
            
            <div id="result" class="text-left space-y-4"></div>

            <section id="feedback-section" class="hidden mt-10 p-6 bg-gray-50 rounded-2xl border border-gray-200 text-left">
                <h2 class="text-xl font-bold mb-4 text-indigo-800">Was this helpful?</h2>
                <form id="feedback-form" class="space-y-4 text-left">
                    <input type="hidden" id="document-hash" name="document_hash">
                    <select id="rating" name="rating" class="w-full p-2 rounded-lg border shadow-sm" required>
                        <option value="">Select Rating</option>
                        <option value="5"> Excellent</option>
                        <option value="4"> Good</option>
                        <option value="3"> Average</option>
                        <option value="2"> Poor (Make it harder)</option>
                        <option value="1"> Very Poor (Make it MUCH harder)</option>
                    </select>
                    <button type="submit" class="bg-gray-800 text-white px-6 py-2 rounded-lg hover:bg-gray-900 transition">
                        Submit Feedback
                    </button>
                    <p id="feedback-status" class="text-sm italic"></p>
                </form>
            </section>
        </div>

        <script>
            const uploadForm = document.getElementById('upload-form');
            const resultDiv = document.getElementById('result');
            const loading = document.getElementById('loading');
            const feedbackSection = document.getElementById('feedback-section');

            uploadForm.onsubmit = async (e) => {{
                e.preventDefault();
                feedbackSection.classList.add('hidden');
                resultDiv.innerHTML = '';
                loading.classList.remove('hidden');

                const formData = new FormData(uploadForm);
                try {{
                    const response = await fetch('/generate_questions', {{ method: 'POST', body: formData }});
                    const data = await response.json();
                    loading.classList.add('hidden');

                    if (response.ok) {{
                        resultDiv.innerHTML = '<h3 class="text-2xl font-bold text-indigo-800 mb-4">Questions</h3><div class="space-y-3">' + 
                            data.questions.map((q, i) => `<div class="p-4 bg-white border-l-4 border-indigo-500 shadow-sm rounded-r-lg">
                                <span class="font-bold text-indigo-500 mr-2">${{i+1}}.</span> ${{q}}
                            </div>`).join('') + '</div>';
                        feedbackSection.classList.remove('hidden');
                        document.getElementById('document-hash').value = data.doc_hash;
                    }} else {{
                        resultDiv.innerHTML = `<p class="text-red-600">Error: ${{data.error}}</p>`;
                    }}
                }} catch (err) {{
                    loading.classList.add('hidden');
                    resultDiv.innerHTML = '<p class="text-red-600">Connection failed.</p>';
                }}
            }};

            document.getElementById('feedback-form').onsubmit = async (e) => {{
                e.preventDefault();
                const status = document.getElementById('feedback-status');
                status.innerText = 'Updating AI persona...';

                const response = await fetch('/submit_feedback', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify({{ rating: document.getElementById('rating').value }})
                }});

                if (response.ok) {{
                    status.innerText = ' Saved! Refreshing...';
                    setTimeout(() => location.reload(), 1500);
                }}
            }};
        </script>
    </body>
    </html>
    """
    return render_template_string(html_content)

@app.route('/generate_questions', methods=['POST'])
def generate_questions():
    global feedback_history
    client = get_gemini_client()

    if client is None:
        return jsonify({"error": "Gemini client not initialized. Check API key."}), 500

    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files['file']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({"error": "Invalid file type"}), 400

    ext = file.filename.rsplit('.', 1)[1].lower()
    if ext == 'pdf':
        document_text = extract_text_from_pdf(file)
    else:
        document_text = file.read().decode('utf-8')

    if not document_text or len(document_text.strip()) < 50:
        return jsonify({"error": "Insufficient content in document."}), 400

    document_text = document_text[:12000]
    doc_hash = hashlib.sha256(document_text.encode()).hexdigest()

    # Dynamic Instruction based on feedback
    system_instruction = "You are a master analytical educator. Generate 5 difficult questions."
    last_rating = feedback_history.get("rating")
    if last_rating and int(last_rating) <= 2:
        system_instruction += " CRITICAL: User found previous questions too easy. Significantly increase complexity."

    try:
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents=f"DOCUMENT:\n{document_text}",
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema={
                    "type": "object",
                    "properties": {
                        "questions": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    }
                }
            )
        )

        generated_data = json.loads(response.text)
        return jsonify({
            "questions": generated_data.get("questions", []),
            "doc_hash": doc_hash
        })

    except Exception as e:
        logger.error(f"Gemini API Error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/submit_feedback', methods=['POST'])
def submit_feedback():
    global feedback_history
    data = request.get_json()
    feedback_history["rating"] = data.get("rating")
    return jsonify({"message": "Feedback saved"}), 200

if __name__ == '__main__':
    app.run(debug=True)
