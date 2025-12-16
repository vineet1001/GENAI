#  Dynamic Learning Tool (DLT)

![Gemini 2.5 Flash](https://img.shields.io/badge/Model-Gemini%202.5%20Flash-blue?logo=google&logoColor=white) 
![Python](https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Framework-Flask-black?logo=flask&logoColor=white)

The **Dynamic Learning Tool (DLT)** is an AI-powered full-stack application that transforms passive reading into active learning. By leveraging the **Gemini 2.5 Flash** model, it analyzes PDF and TXT documents to generate high-level analytical questions that adapt to the user's intellectual level via a real-time feedback loop.

---

##  Key Features

* **Intelligent PDF Parsing**: Uses `pypdf` to extract high-fidelity text from binary PDF streams entirely in memory.
* **Closed-Loop Feedback System**: Backend logic that tracks user ratings to dynamically adjust AI difficulty for future generations.
* **JSON Schema Enforcement**: Guarantees that the AI response is always a clean, parseable JSON object.
* **Responsive Async UI**: A single-page interface providing instant feedback without page reloads.

---

## Setup & Installation

### 1. Prerequisites
* **Python 3.9** or higher.
* A **Google Gemini API Key** (Available via [Google AI Studio](https://aistudio.google.com/)).

### 2. Clone and Install
```bash
# Clone the repository
git clone [https://github.com/yourusername/dlt-gemini-app.git](https://github.com/yourusername/dlt-gemini-app.git)
cd dlt-gemini-app

# Install dependencies
pip install flask google-genai pypdf werkzeug
```

### 3. API Configuration
For security, this application reads your API key from the system environment. **Do not hardcode your key into the script.**

**Windows (PowerShell):**
```powershell
$env:GOOGLE_API_KEY="your_actual_key_here"
```

**Mac/Linux:**
```bash
export GOOGLE_API_KEY="your_actual_key_here"
```

### 4. Running the App
```bash
python app.py
```
Open your browser to `http://127.0.0.1:5000`.

---

##  Mandatory API Key Usage Disclaimer

**IMPORTANT: READ BEFORE USE**

1.  **Personal Responsibility**: This project requires a Google Gemini API Key. The user is solely responsible for any costs or quota usage associated with their API key.
2.  **Credential Security**: Never hardcode your API key in the source code (`app.py`). Use environment variables to keep your credentials safe.
3.  **Public Exposure**: If you are using a public repository (like GitHub), ensure your API key is **never committed**. Use a `.gitignore` file to exclude `.env` files.
4.  **No Liability**: The developers of this tool are not responsible for accidental exposure of keys or unauthorized charges on your Google account.

---

##  Prompt Engineering Strategy

The DLT utilizes a **Dynamic Contextual Injection** strategy:
1.  **Persona Assignment**: AI is cast as a "Master Analytical Educator" to ensure academic rigor.
2.  **Schema Enforcement**: Strict JSON output via `response_mime_type` to ensure stable UI rendering.
3.  **Adaptability**: Logic checks previous ratings; if a user rates questions poorly (≤ 2), the system injects instructions to significantly increase complexity in the next request.
