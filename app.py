import os
import io
import json
import logging
import hashlib
from flask import Flask, request, jsonify, render_template_string
from google import genai
from pypdf import PdfReader
from werkzeug.utils import secure_filename 


app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
ALLOWED_EXTENSIONS = {'txt', 'pdf'}


feedback_history = {
    "rating": None,
    "comment": None
}

# Gemini Client setup
client = None
try:
    client = genai.Client()
except Exception as e:
    print(f"Error initializing Gemini client: {e}")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)



def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text_from_pdf(pdf_file) -> str:
    try:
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



@app.route('/', methods=['GET'])
def index():
    last_rating_display = feedback_history.get("rating", "N/A")
    last_comment_display = feedback_history.get("comment", "None")

    html_content = f"""
    <!doctype html>
    <title>Dynamic Learning Summary Tool</title>
    <style>
        body {{ font-family: sans-serif; max-width: 800px; margin: auto; padding: 20px; }}
        #feedback-section {{ margin-top: 30px; padding: 20px; border: 1px solid #ccc; border-radius: 5px; }}
        .rating-label {{ font-weight: bold; }}
        .current-status {{ background: #f0f0f0; padding: 10px; margin-bottom: 20px; }}
    </style>

    <h1>Upload Document for Question Generation (DLT)</h1>

    <div class="current-status">
        <strong>Last Feedback Rating:</strong> {last_rating_display}
    </div>

    <form id="upload-form" enctype="multipart/form-data">
        <input type="file" name="file" accept=".pdf,.txt" required>
        <button type="submit">Analyze Document</button>
    </form>

    <hr>
    <div id="result"></div>

    <div id="feedback-section" style="display:none;">
        <h2>Evaluation / Feedback</h2>
        <form id="feedback-form">
            <input type="hidden" id="document-hash" name="document_hash">

            <label class="rating-label">Rate the questions (1–5):</label><br>
            <select id="rating" name="rating" required>
                <option value="">-- Select --</option>
                <option value="5">5 – Excellent</option>
                <option value="4">4 – Good</option>
                <option value="3">3 – Average</option>
                <option value="2">2 – Poor</option>
                <option value="1">1 – Very Poor</option>
            </select>

            <br><br>

            <label class="rating-label">Comment (optional):</label>
            <textarea id="comment" name="comment" rows="3" style="width:100%;"></textarea>

            <br><br>
            <button type="submit">Submit Feedback</button>
            <p id="feedback-status"></p>
        </form>
    </div>

    <script>
        const uploadForm = document.getElementById('upload-form');
        const resultDiv = document.getElementById('result');
        const feedbackSection = document.getElementById('feedback-section');
        const feedbackForm = document.getElementById('feedback-form');

        // ---- Upload Handler ----
        uploadForm.onsubmit = async (e) => {{
            e.preventDefault();
            feedbackSection.style.display = 'none';
            resultDiv.innerHTML = '<h3>Analyzing document...</h3>';

            const formData = new FormData(uploadForm);

            try {{
                const response = await fetch('/generate_questions', {{
                    method: 'POST',
                    body: formData
                }});

                const data = await response.json();

                if (response.ok) {{
                    resultDiv.innerHTML =
                        '<h3>Generated Questions</h3><ol>' +
                        data.questions.map(q => `<li>${{q}}</li>`).join('') +
                        '</ol>';

                    feedbackSection.style.display = 'block';
                    document.getElementById('document-hash').value = data.doc_hash;
                    feedbackForm.reset();
                }} else {{
                    resultDiv.innerHTML = '<p>Error: ' + data.error + '</p>';
                }}
            }} catch (err) {{
                resultDiv.innerHTML = '<p>Server connection failed.</p>';
            }}
        }};

        // ---- Feedback Handler ----
        feedbackForm.onsubmit = async (e) => {{
            e.preventDefault();
            const status = document.getElementById('feedback-status');
            status.innerText = 'Submitting...';

            const payload = {{
                rating: document.getElementById('rating').value,
                comment: document.getElementById('comment').value,
                document_hash: document.getElementById('document-hash').value
            }};

            try {{
                const response = await fetch('/submit_feedback', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify(payload)
                }});

                if (response.ok) {{
                    status.innerText = ' Feedback submitted!';
                    setTimeout(() => location.reload(), 1500);
                }} else {{
                    status.innerText = ' Failed to submit feedback';
                }}
            }} catch {{
                status.innerText = ' Server error';
            }}
        }};
    </script>
    """
    return render_template_string(html_content)


@app.route('/generate_questions', methods=['POST'])
def generate_questions():
    global feedback_history

    if client is None:
        return jsonify({"error": "Gemini client not initialized"}), 500

    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files['file']
    filename = secure_filename(file.filename)

    if filename == '' or not allowed_file(filename):
        return jsonify({"error": "Invalid file type"}), 400

    ext = filename.rsplit('.', 1)[1].lower()

    if ext == 'pdf':
        document_text = extract_text_from_pdf(file)
    else:
        document_text = file.read().decode('utf-8')

    if not document_text or len(document_text.strip()) < 50:
        return jsonify({"error": "Insufficient text"}), 400

   
    document_text = document_text[:12000]
    doc_hash = hashlib.sha256(document_text.encode()).hexdigest()

   
    system_instruction = (
        "You are a master analytical educator. Generate exactly 5 difficult, "
        "deep-reasoning questions based strictly on the document."
    )

    
    last_rating = feedback_history.get("rating")
    last_comment = feedback_history.get("comment", "")

    if last_rating:
        try:
            rating_int = int(last_rating)
            if rating_int <= 2:
                system_instruction += (
                    f" CRITICAL: Previous feedback was poor ({last_rating}). "
                    f"You MUST increase complexity significantly. Comment: {last_comment}"
                )
            elif rating_int >= 4:
                system_instruction += " Maintain this high level of complexity."
        except ValueError:
            pass 

    prompt = f"DOCUMENT:\n{document_text}"
    
   
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=genai.types.GenerateContentConfig(

                system_instruction=system_instruction, 
                response_mime_type="application/json",
                response_schema={
                    "type": "object",
                    "properties": {
                        "questions": {
                            "type": "array",
                            "description": "A list of 5 complex, analytical questions based on the document.",
                            "items": {"type": "string"}
                        }
                    }
                }
            )
        )

        
        raw_text = response.text.strip()
        
        
        if raw_text.startswith('```json'):
            raw_text = raw_text[7:]
        if raw_text.endswith('```'):
            raw_text = raw_text[:-3]
        
        raw_text = raw_text.strip()
        
    
        generated_data = json.loads(raw_text)
        
        return jsonify({
            "questions": generated_data.get("questions", []), 
            "doc_hash": doc_hash 
        })

    except Exception as e:
        logger.error(f"Gemini API Error: {e}")
        return jsonify({"error": f"Gemini generation failed. Check terminal for details. Error: {e}"}), 500

# --- Feedback Route ---
@app.route('/submit_feedback', methods=['POST'])
def submit_feedback():
    global feedback_history
    data = request.get_json()

    if not data or 'rating' not in data:
        return jsonify({"error": "Invalid feedback"}), 400

    feedback_history["rating"] = data["rating"]
    feedback_history["comment"] = data.get("comment", "")

    logger.info(f"Feedback stored: {feedback_history}")
    return jsonify({"message": "Feedback saved"}), 200

if __name__ == '__main__':
    app.run(debug=True)
