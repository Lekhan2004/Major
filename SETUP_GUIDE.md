# RAG Chatbot - Complete Setup Guide

## For Your Friend's Laptop

### 1. Prerequisites

Install these before starting:
- **Python 3.10+** (download from python.org)
- **PostgreSQL** (download from postgresql.org)
- **Ollama** (download from ollama.ai/download)
- **Git** (optional, for cloning)

### 2. Clone/Copy Project

```bash
# If using Git
git clone <your-repo-url>
cd chatbot

# Or just copy the entire chatbot folder
```

### 3. Create Virtual Environment

```bash
# Navigate to backend
cd backend

# Create venv (DO NOT upload this folder!)
python -m venv ../venv

# Activate venv
# Windows:
..\venv\Scripts\activate

# Linux/Mac:
source ../venv/bin/activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

This installs everything:
- Django
- PostgreSQL adapter
- RAG libraries (ChromaDB, Ollama client)
- LLM APIs (Gemini, OpenAI)
- PDF parsing

### 5. Setup PostgreSQL

```sql
-- Create database
CREATE DATABASE chats;

-- Create user (optional)
CREATE USER chatbot_user WITH PASSWORD 'yourpassword';
GRANT ALL PRIVILEGES ON DATABASE chats TO chatbot_user;
```

### 6. Configure Environment

```bash
# Copy example env file
cp .env.example .env

# Edit .env with your details
```

**`.env` file:**
```env
GEMINI_API_KEY=your_key_here
OPENAI_API_KEY=optional
DATABASE_URL=postgres://user:password@localhost:5432/chats
LLM_PROVIDER=ollama
EMBEDDING_PROVIDER=ollama
```

### 7. Run Migrations

```bash
python manage.py migrate
```

### 8. Create Admin User

```bash
python manage.py createsuperuser
```

Enter username, email, password.

### 9. Pull Mistral Model

```bash
ollama pull mistral
```

### 10. Process Documents (If ChromaDB Not Included)

If ChromaDB folder (`chroma_db/`) is NOT in the repo:

```bash
python process_all_docs.py
```

This generates embeddings for the sample documents.

### 11. Start Server

```bash
python manage.py runserver
```

Server runs at: `http://localhost:8000`

### 12. Test API

```bash
# Test chat
POST http://localhost:8000/api/chat/
{
  "conversation_id": 1,
  "message": "What is the Fundamental Theorem of Calculus?"
}
```

### 13. Frontend (Optional)

```bash
cd ../frontend
npm install
npm run dev
```

Frontend runs at: `http://localhost:5173`

---

## Quick Troubleshooting

**No module named 'django':**
- Activate venv: `..\venv\Scripts\activate`

**Database connection error:**
- Check PostgreSQL is running
- Verify DATABASE_URL in `.env`

**Ollama connection failed:**
- Start Ollama desktop app
- Run `ollama list` to verify Mistral is installed

**RAG returns 0 results:**
- Run `python process_all_docs.py`
- Check ChromaDB folder exists

---

**That's it!** Your friend should have a working RAG chatbot! 🚀
