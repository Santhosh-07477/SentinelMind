# SentinelMind
Sovereign On-Premise Agentic AI Workbench
# SENTINELMIND

### Sovereign On-Premise Agentic AI Workbench

**BRING AI TO THE DATA — NOT DATA TO AI.**

<p align="center">
  An AI-powered workbench designed for confidential industrial environments.
</p>

---

## 🚀 Project Overview

SentinelMind is a Sovereign On-Premise Agentic AI Workbench designed to support confidential industrial operations through locally hosted AI capabilities.

The platform brings together document intelligence, AI-powered assistance, multimodal inspection, agentic workflows and report generation within an on-premise application environment.

Instead of relying entirely on external cloud AI services, SentinelMind aims to keep sensitive industrial information within the organization's infrastructure.

## 🎯 Problem Statement

Industrial organizations handle sensitive operational information such as:

- Equipment manuals
- Standard Operating Procedures (SOPs)
- Inspection reports
- Maintenance records
- Technical documents

Using external AI services to process confidential information can introduce data privacy and security concerns.

SentinelMind addresses this challenge through a locally hosted AI workbench.

## ✨ Key Features

### 1. AI Workbench
Interact with locally hosted language models to obtain AI-powered assistance.

### 2. Document Intelligence
Retrieve relevant information from uploaded documents using Retrieval-Augmented Generation (RAG).

### 3. Multimodal AI & Visual Inspection
Support image and scanned-document processing through OCR and image-processing components.

### 4. Agentic AI Orchestrator
Organize supported tasks into structured AI workflows.

### 5. Secure Sandbox
Provide a controlled environment for supported task execution.

### 6. Report Generation
Generate structured reports based on processed information.

### 7. Audit Logging
Maintain records of supported application activities.

### 8. Local Database
Use SQLite for application data storage.

## 🏗️ Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite |
| Backend | Python, FastAPI |
| AI Runtime | Ollama |
| Language Model | Llama 3.2 1B |
| Database | SQLite |
| OCR | RapidOCR |
| Image Processing | OpenCV |
| PDF Processing | PyMuPDF |
| Development | Visual Studio Code |

## 🧠 System Architecture

```text
             USER
               |
               v
       REACT FRONTEND
               |
               v
        FASTAPI BACKEND
               |
       +-------+--------+
       |       |        |
       v       v        v
   AI MODEL   RAG    MULTIMODAL
   (OLLAMA)  ENGINE   PROCESSING
       |       |        |
       +-------+--------+
               |
               v
        SQLITE DATABASE
               |
               v
       RESULTS & REPORTS
```

## 📂 Project Structure

```text
SentinelMind/
│
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── vite.config.js
│
├── backend/
│   ├── app/
│   ├── main.py
│   └── requirements.txt
│
├── sample_data/
│
├── START_SENTINELMIND.bat
├── run_app.bat
├── .gitignore
└── README.md
```

*This is the intended repository structure; individual files may vary.*

## ⚙️ Installation & Setup

### Prerequisites

- Python 3.10 or later
- Node.js and npm
- Ollama
- Git

### 1. Clone the Repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd SentinelMind
```

### 2. Download the AI Model

```bash
ollama pull llama3.2:1b
```

### 3. Backend Setup

```bash
cd backend
python -m venv venv
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the backend:

```bash
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

### 4. Frontend Setup

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

### 5. Access the Application

| Service | Address |
|---|---|
| Frontend | http://localhost:5173 |
| Backend | http://localhost:8000 |
| API Documentation |
