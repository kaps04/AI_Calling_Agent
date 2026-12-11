# AI-Powered Business Calling Agent

A local-first, intelligent voice automation platform that combines Agentic AI, Large Language Models, Retrieval-Augmented Generation (RAG), and SIP telephony to automate customer interactions and business operations.

The system supports text conversations, browser-based voice interactions, and inbound and outbound SIP telephone calls through a unified AI backend.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi)
![React](https://img.shields.io/badge/React-Frontend-61DAFB?logo=react)
![LangGraph](https://img.shields.io/badge/LangGraph-Agentic_AI-orange)
![Ollama](https://img.shields.io/badge/Ollama-Local_LLM-black)
![Asterisk](https://img.shields.io/badge/Asterisk-Telephony-red)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?logo=sqlite)
![Status](https://img.shields.io/badge/Status-Active_Development-green)

---

## Overview

I developed this project to explore how agentic AI, local language models, speech processing, and traditional telephony infrastructure can be integrated to build intelligent business automation systems.

Unlike a conventional chatbot, this system maintains conversational context, identifies customer intent, retrieves company-specific knowledge, executes structured business workflows, and communicates through SIP telephone calls.

The core AI components operate locally without relying on paid LLM, speech recognition, or speech synthesis APIs.

## Key Features

### Agentic AI

- Local LLM inference using Qwen and Ollama.
- Stateful agent orchestration using LangGraph.
- Hybrid rule-based and LLM-based intent classification.
- Multi-turn conversational memory.
- Dynamic workflow routing.
- Context switching and workflow resumption.
- Structured tool execution.
- Input validation and confirmation handling.

### Voice Automation

- Local speech-to-text using Faster-Whisper.
- Natural speech synthesis using Piper.
- Browser-based microphone interaction.
- Voice activity and silence detection.
- Spoken number and identifier normalization.
- Automatic audio playback.
- Speech processing latency monitoring.

### SIP Telephony

- Asterisk-based PBX integration.
- Inbound SIP telephone calls.
- Authorized outbound SIP telephone calls.
- Linphone softphone integration.
- Python-based Asterisk Gateway Interface (AGI).
- SIP endpoint registration monitoring.
- Active call monitoring.
- Persistent telephone session history.
- Telephone call analytics.

### Retrieval-Augmented Generation (RAG)

- Semantic knowledge retrieval using ChromaDB.
- Vector embeddings for company knowledge.
- Context-aware response generation.
- Retrieval relevance filtering.
- Fallback responses for unsupported questions.

### Business Workflow Automation

| Workflow | Functionality |
|---|---|
| Customer Registration | Collect and store customer information |
| Customer Lookup | Retrieve existing customer records |
| Identity Verification | Session-based demonstration OTP verification |
| Customer Updates | Validate and update customer information |
| Order Tracking | Retrieve order status from SQLite |
| Support Tickets | Create persistent customer support tickets |
| Appointment Requests | Collect and store pending appointment requests |
| Lead Qualification | Capture potential customer information |

### Interactive Dashboard

- Live text conversations.
- Browser-based voice console.
- Telephone management.
- Inbound and outbound call statistics.
- Conversation history.
- Session summaries.
- Intent distribution.
- AI performance analytics.
- STT, API, and TTS latency monitoring.

---

## System Architecture

```mermaid
flowchart TD
    A[React Dashboard] --> B[FastAPI Backend]
    C[Linphone SIP Client] <-->|SIP / RTP| D[Asterisk PBX]
    D <--> E[Python AGI Bridge]
    E <-->|SSH Reverse Tunnel| B

    B --> F[Faster-Whisper STT]
    B --> G[LangGraph Agent]
    B --> H[Piper TTS]

    G --> I[Intent Classification]
    G --> J[Conversation Memory]
    G --> K[Context Management]

    G --> L[Ollama / Qwen LLM]
    G --> M[RAG Engine]
    G --> N[Business Workflows]

    M --> O[ChromaDB]
    N --> P[SQLite Database]

    B --> Q[Call History and Analytics]
    Q --> P
```

### Voice Processing Pipeline

```mermaid
flowchart LR
    A[Customer Speech] --> B[Audio Recording]
    B --> C[Voice Activity Detection]
    C --> D[Speech Recognition]
    D --> E[Intent Classification]
    E --> F[LangGraph Workflow]
    F --> G[Response Generation]
    G --> H[Speech Synthesis]
    H --> I[Audio Playback]
```

### Communication Channels

The application provides three interfaces that share the same AI backend.

| Channel | Communication | Purpose |
|---|---|---|
| Text Chat | HTTP REST API | Text-based customer interaction |
| Browser Voice | Microphone and HTTP | Web-based voice assistance |
| SIP Telephone | SIP, RTP and AGI | Telephone-based customer interaction |

---

## Technology Stack

| Category | Technology |
|---|---|
| Programming Language | Python |
| Backend | FastAPI, Uvicorn |
| Frontend | React, Vite |
| Agent Framework | LangGraph |
| LLM Runtime | Ollama |
| Language Model | Qwen 2.5 1.5B |
| Speech Recognition | Faster-Whisper |
| Speech Synthesis | Piper |
| Vector Database | ChromaDB |
| Relational Database | SQLite |
| Telephony | Asterisk, SIP, RTP |
| Softphone | Linphone |
| Audio Processing | FFmpeg |
| Virtualization | Multipass, Ubuntu |
| Networking | SSH Reverse Port Forwarding |
| API Communication | REST API |
| Version Control | Git, GitHub |

---

## Project Structure

```text
ai_calling_agent/
|
|-- main.py                      # FastAPI application
|-- agent.py                     # Basic AI agent
|-- agent_memory.py              # Stateful LangGraph agent
|-- intent.py                    # Intent classification
|-- context_manager.py           # Conversation context management
|-- tools.py                     # Business tools
|
|-- stt.py                       # Speech recognition
|-- tts.py                       # Speech synthesis
|-- vad.py                       # Voice activity detection
|-- audio_recorder.py            # Audio recording
|-- speech_utils.py              # Speech normalization
|-- voice_agent.py               # Voice interaction
|
|-- rag.py                       # Knowledge retrieval
|-- build_kb.py                  # Knowledge indexing
|-- knowledge/                   # Company knowledge documents
|
|-- database.py                  # Database initialization
|-- customer_database.py         # Customer data storage
|-- customer_service.py          # Customer operations
|-- customer_router.py           # Customer APIs
|-- customer_workflow.py         # Customer registration
|-- customer_update_workflow.py   # Customer updates
|
|-- identity_service.py          # Identity verification
|-- identity_workflow.py         # Verification workflow
|
|-- ticket_database.py            # Ticket storage
|-- ticket_service.py             # Ticket operations
|-- ticket_workflow.py            # Ticket creation
|-- business_workflow.py          # Additional business workflows
|
|-- call_history.py               # Conversation history
|-- call_utils.py                 # Call utilities
|-- history_router.py             # History and analytics APIs
|
|-- telephony_service.py          # Asterisk integration
|-- telephony_router.py           # Telephony APIs
|-- telephony_history.py          # Telephone session storage
|
|-- telephony/
|   |-- ai_phone_agent.py         # Python AGI bridge
|   |-- config/
|       |-- extensions.conf
|       |-- pjsip.conf.example
|
|-- frontend/
|   |-- src/
|       |-- App.jsx
|       |-- App.css
|       |-- index.css
|       |-- audioRecorder.js
|       |-- vad.js
|       |-- components/
|           |-- TelephonyPanel.jsx
|
|-- scripts/
|   |-- start_backend.sh
|   |-- start_frontend.sh
|   |-- start_telephony.sh
|   |-- start_tunnel.sh
|
|-- evaluate_agent.py
|-- evaluation_results.csv
|-- requirements.txt
|-- .env.example
|-- .gitignore
|-- README.md
```

---

## Getting Started

### Prerequisites

- Python 3.13 or compatible version
- Node.js and npm
- Git
- Ollama
- FFmpeg
- Multipass, Asterisk and Linphone for SIP telephony
- Recommended: 16 GB RAM

The reference development environment is macOS with an Ubuntu virtual machine running Asterisk.

### 1. Clone the Repository

```bash
git clone <repository-url>
cd ai_calling_agent
```

### 2. Create a Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Python Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Environment Variables

```bash
cp .env.example .env
```

Example configuration:

```dotenv
API_HOST=127.0.0.1
API_PORT=8000

WHISPER_MODEL=tiny

ASTERISK_VM_NAME=asterisk-vm
ASTERISK_HOST=192.168.252.2
```

Update the configuration according to your local environment.

### 5. Configure Ollama

Download the local language model:

```bash
ollama pull qwen2.5:1.5b
```

Verify installation:

```bash
ollama list
```

Start Ollama if it is not already running:

```bash
ollama serve
```

### 6. Configure Speech Models

Download the configured Faster-Whisper model:

```bash
python -c "from faster_whisper import WhisperModel; WhisperModel('tiny', device='cpu', compute_type='int8')"
```

Download the Piper voice model and its configuration file:

```text
en_US-lessac-medium.onnx
en_US-lessac-medium.onnx.json
```

Place them inside the `voices/` directory according to the paths configured in `tts.py`.

Model files are excluded from version control.

### 7. Initialize Database and Knowledge Base

Initialize the sample order database:

```bash
python database.py
```

Build the vector knowledge base:

```bash
python build_kb.py
```

### 8. Install Frontend Dependencies

```bash
npm --prefix frontend install
```

### 9. Configure Startup Scripts

```bash
chmod +x scripts/*.sh
```

---

## Running the Application

### Start the Backend

```bash
./scripts/start_backend.sh
```

Backend:

http://127.0.0.1:8000

Interactive API documentation:

http://127.0.0.1:8000/docs

### Start the Frontend

Open a separate terminal:

```bash
./scripts/start_frontend.sh
```

Dashboard:

http://localhost:5173

### Verify Backend Connectivity

```bash
curl http://127.0.0.1:8000/health
```

Text and browser-based voice interactions can operate independently of the telephone server.

---

## SIP Telephony Integration

The telephony architecture uses Asterisk running inside an Ubuntu virtual machine managed through Multipass.

```mermaid
sequenceDiagram
    participant C as Linphone
    participant A as Asterisk
    participant P as Python AGI
    participant B as FastAPI
    participant L as AI Agent

    C->>A: Initiate SIP call
    A->>P: Execute AGI script
    P->>A: Record customer audio
    C->>A: Customer speech
    A->>P: Recorded audio
    P->>B: Transcription request
    B-->>P: Transcribed text
    P->>B: Conversation request
    B->>L: Execute workflow
    L-->>B: Agent response
    B-->>P: Response text
    P->>B: Speech synthesis request
    B-->>P: Generated audio
    P->>A: Play response
    A-->>C: AI voice response
```

### Create the Ubuntu VM

```bash
multipass launch 24.04 \
  --name asterisk-vm \
  --cpus 2 \
  --memory 2G \
  --disk 10G
```

Install Asterisk and FFmpeg:

```bash
multipass exec asterisk-vm -- sudo apt update
multipass exec asterisk-vm -- sudo apt install -y asterisk ffmpeg
```

### Configure Asterisk

Example configuration files are available in:

```text
telephony/config/pjsip.conf.example
telephony/config/extensions.conf
```

Configure SIP endpoints, authentication, transport settings, and dialplan routing.

### Deploy the AGI Bridge

```bash
multipass transfer \
  telephony/ai_phone_agent.py \
  asterisk-vm:/home/ubuntu/ai_phone_agent.py
```

```bash
multipass exec asterisk-vm -- sudo install \
  -m 755 \
  /home/ubuntu/ai_phone_agent.py \
  /usr/share/asterisk/agi-bin/ai_phone_agent.py
```

### Start Telephony Services

```bash
./scripts/start_telephony.sh
```

After configuring SSH key authentication, start the reverse tunnel:

```bash
./scripts/start_tunnel.sh
```

Verify backend connectivity from the VM:

```bash
multipass exec asterisk-vm -- \
  curl http://127.0.0.1:8000/health
```

### Linphone Configuration

| Setting | Reference Value |
|---|---|
| SIP Username | 1001 |
| SIP Server | Asterisk VM IP address |
| SIP Port | 5060 |
| Transport | UDP |
| Password | Configured SIP credential |
| AI Agent Extension | 6000 |

### Inbound Calls

From Linphone, dial:

```text
sip:6000@<VM_IP_ADDRESS>
```

Asterisk answers the call and connects the customer to the AI agent.

### Outbound Calls

The Telephone dashboard allows authorized outbound call initiation to configured SIP endpoints.

The backend validates the destination, registration status, active call availability, and explicit confirmation before requesting call origination.

Public mobile and landline connectivity requires additional SIP trunk or PSTN integration.

---

 


The project includes independent component tests, integration scripts, and evaluation utilities for AI workflows.

### Run Agent Evaluation

```bash
python evaluate_agent.py
```

Evaluation results are exported to:

```text
evaluation_results.csv
```

### Run Component Tests

```bash
python test_speech_utils.py
python test_customer_integration.py
python test_customer_update.py
python test_identity.py
python test_ticket.py
python test_telephony.py
```

Some tests require initialized databases and running services.

### Validate Python Dependencies

```bash
python -m pip check
```

### Validate Frontend Build

```bash
npm --prefix frontend run build
```

### Observed Performance

An example speech recognition API test returned:

```json
{
  "text": "Where is my order?",
  "latency": 0.437
}
```

This represents approximately 437 milliseconds for one transcription request in the local development environment.

It does not represent average performance or complete end-to-end voice response latency.

---


## Privacy and Data Handling

The application is designed for local development and experimentation.





## Acknowledgments

This project builds upon several open-source technologies:

- Python
- FastAPI
- React
- LangGraph
- Ollama
- Qwen
- Faster-Whisper
- Piper
- ChromaDB
- Asterisk
- Linphone
- FFmpeg

Third-party libraries and models are subject to their respective licenses.

---

**AI-Powered Business Calling Agent — Exploring the intersection of Agentic AI, Voice Automation, and Intelligent Business Systems.**