# AI Chatbot Project - Complete Setup Guide

## 🎯 Project Overview

This is a full-stack AI chatbot application with:
- **Backend**: Django REST API with AI integration (Gemini/OpenAI)
- **Frontend**: Modern React application with beautiful UI

## 📁 Project Structure

```
chatbot/
├── backend/              # Django REST API
│   ├── aiagent/         # AI service & chat endpoint
│   ├── conversations/   # Conversation & message models
│   ├── backend/         # Django settings
│   └── manage.py
├── frontend/            # React application
│   └── src/
│       ├── App.jsx      # Main chat component
│       ├── App.css      # Component styles
│       └── index.css    # Global design system
└── venv/                # Python virtual environment
```

## 🚀 Quick Start

### 1. Start the Backend (Django)

```bash
# Navigate to backend directory
cd backend

# Activate virtual environment (if not already activated)
# On Windows:
..\venv\Scripts\activate

# Run migrations (if not done)
python manage.py migrate

# Start Django server
python manage.py runserver
```

The backend will run at: `http://localhost:8000`

### 2. Start the Frontend (React)

Open a NEW terminal window:

```bash
# Navigate to frontend directory
cd frontend

# Start the development server
npm run dev
```

The frontend will run at: `http://localhost:5173`

### 3. Access the Application

Open your browser and go to:
```
http://localhost:5173
```

## 🎨 Features

### Chat Interface
- ✅ Real-time messaging with AI
- ✅ Beautiful gradient UI with dark theme
- ✅ Typing indicators
- ✅ Message timestamps
- ✅ Auto-scrolling

### Conversation History
- ✅ View all past conversations
- ✅ Switch between conversations
- ✅ Create new chats
- ✅ Responsive sidebar

### Backend Features
- ✅ RESTful API endpoints
- ✅ Message persistence
- ✅ Conversation memory
- ✅ AI integration (Gemini/OpenAI)
- ✅ CORS enabled for frontend

## 📡 API Endpoints

### Chat
- `POST /api/chat/` - Send message and get AI response
  ```json
  {
    "message": "Hello!",
    "conversation_id": 1  // optional
  }
  ```

### Conversations
- `GET /api/conversations/` - List all conversations
- `GET /api/conversations/:id/messages/` - Get messages for a conversation

## 🎨 Design System

The frontend uses a modern design system with:
- **Colors**: Deep purple gradients, dark theme
- **Typography**: Inter font family
- **Animations**: Smooth transitions, typing indicators
- **Responsive**: Mobile, tablet, desktop layouts

## 🔧 Configuration

### Backend CORS Settings
Located in `backend/backend/settings.py`:
```python
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
```

### Frontend API URL
Located in `frontend/src/App.jsx`:
```javascript
const API_BASE_URL = 'http://localhost:8000/api';
```

## 🛠️ Development

### Backend Dependencies
- Django 5.2
- Django REST Framework
- django-cors-headers
- Google Generative AI (Gemini)

### Frontend Dependencies
- React 18
- Vite (build tool)
- Modern CSS3

## 📱 Responsive Design

The app is fully responsive:
- **Desktop**: Full sidebar + chat
- **Tablet**: Collapsible sidebar
- **Mobile**: Overlay sidebar with menu button

## 🎯 Next Steps

1. ✅ Backend is working perfectly
2. ✅ Frontend is created and styled
3. ✅ CORS is configured
4. ✅ Both servers are running

You can now:
- Start chatting with the AI
- View conversation history
- Create multiple conversations
- Switch between conversations

## 🐛 Troubleshooting

### Backend not responding
- Check if Django server is running on port 8000
- Verify database migrations are applied
- Check .env file for API keys

### Frontend can't connect to backend
- Verify CORS settings in Django
- Check if both servers are running
- Check browser console for errors

### Port already in use
- Backend: Change port with `python manage.py runserver 8001`
- Frontend: Change port in vite.config.js

## 📝 Notes

- The backend uses a temporary user (first user in database)
- Authentication will be added in future updates
- AI responses use Gemini by default (can switch to OpenAI)

Enjoy your beautiful AI chatbot! 🚀
