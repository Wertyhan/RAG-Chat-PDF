# 🧠 AI Recruiter: Intelligent Resume Analyzer & RAG Chat

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.109-green)
![Gemini](https://img.shields.io/badge/AI-Google%20Gemini%20Pro-orange)
![OCR](https://img.shields.io/badge/OCR-Google%20Cloud%20Vision-red)

**An end-to-end Intelligent Document Processing (IDP) platform designed to automate the recruitment screening process.**

This application ingests candidate resumes (PDFs or Images), uses enterprise-grade OCR to digitize them, extracts structured data (Entities) into a standardized format, and enables recruiters to "chat" with the candidate's profile using Retrieval-Augmented Generation (RAG).

---

## ✨ Key Features

- **📄 Multi-Format Ingestion:** Seamlessly handles **PDFs**, **JPGs**, and **PNGs**. Even scanned/flat documents are processed via optical character recognition.
- **👀 Enterprise OCR:** Integrated with **Google Cloud Vision API** for high-accuracy text detection, surpassing traditional open-source tools (like Tesseract) on complex layouts.
- **🧩 Structured Entity Extraction:** Utilizes LLM (Gemini Pro) + **Pydantic** to strictly parse unstructured text into a JSON schema (Name, Email, Skills, Experience).
- **💬 Context-Aware Chat (RAG):** Ask questions like _"Does this candidate have experience with AWS?"_ and get answers based _strictly_ on the resume content, minimizing hallucinations.
- **⚡ Modern Async Backend:** Built on **FastAPI** for high performance and non-blocking I/O operations.

---

## 📸 Demo

### 1. Structured Extraction (The "Recruiter View")

_Automatically parses the resume into a clean dashboard._

![Dashboard Demo](./assets/dashboard_demo.png)

### 2. RAG Chat Interaction

_Asking specific questions about the candidate's skills._

![Chat Demo](./assets/chat_demo.png)

---

## 🛠️ Tech Stack

- **Core:** Python 3.11
- **API Framework:** FastAPI, Uvicorn
- **LLM Orchestration:** LangChain (LCEL)
- **Models:** Google Gemini-1.5-Pro (Reasoning), text-embedding-001
- **Vision/OCR:** Google Cloud Vision API, Poppler (PDF-to-Image)
- **Vector Store:** ChromaDB (Local persistent storage)
- **Frontend:** Vanilla JS / HTML5 / CSS3 (Single Page Application)

---

## 🚀 Getting Started

### Prerequisites

- Python 3.10+
- **Google Cloud Project** with **Vision API** enabled.
- **Google AI Studio** API Key.
- **Poppler** installed on your machine (for PDF processing).

### Installation

1.  **Clone the repository**

    ```bash
    git clone [https://github.com/yourusername/ai-recruiter.git](https://github.com/yourusername/ai-recruiter.git)
    cd ai-recruiter
    ```

2.  **Create Virtual Environment**

    ```bash
    python -m venv venv
    # Windows
    .\venv\Scripts\activate
    # Mac/Linux
    source venv/bin/activate
    ```

3.  **Install Dependencies**

    ```bash
    pip install -r requirements.txt
    ```

4.  **Setup Environment Variables**
    Create a `.env` file in the root directory:

    ```ini
    GOOGLE_API_KEY="your_gemini_api_key_here"

    # Path to your local Poppler bin folder (Adjust version if needed)
    # Example for Windows:
    POPPLER_BIN_PATH="C:\Program Files\poppler-25.11.0\Library\bin"
    ```

5.  **Google Cloud Credentials**
    - Download your Service Account JSON key (with `Cloud Vision API User` or `Editor` role).
    - Rename it to `service_account_key.json`.
    - Place it in the root folder of the project.

### Running the App

```bash
uvicorn api:app --reload
```

Open your browser at `http://127.0.0.1:8000`.

## 🔮 Architecture

### Current State (PoC)

`Client` -> `FastAPI (Sync OCR + Local ChromaDB)` -> `Response`
