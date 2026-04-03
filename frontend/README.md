# AI Chatbot Frontend

A beautiful, modern React frontend for the AI Chatbot application.

## Features

✨ **Modern UI/UX**
- Sleek dark theme with vibrant gradients
- Smooth animations and micro-interactions
- Responsive design for all screen sizes
- Premium glassmorphism effects

💬 **Chat Interface**
- Real-time messaging with AI assistant
- Typing indicators
- Message timestamps
- Auto-scrolling to latest messages

📚 **Conversation History**
- View all past conversations
- Quick navigation between chats
- Create new conversations
- Conversation metadata (date, status)

## Tech Stack

- **React 18** - UI framework
- **Vite** - Build tool and dev server
- **CSS3** - Custom styling with modern features
- **Fetch API** - REST API communication

## Getting Started

### Prerequisites

- Node.js (v16 or higher)
- npm or yarn
- Django backend running on `http://localhost:8000`

### Installation

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm run dev
```

4. Open your browser and navigate to:
```
http://localhost:5173
```

## API Integration

The frontend connects to the Django backend at `http://localhost:8000/api/`

### Endpoints Used

- `GET /api/conversations/` - Fetch all conversations
- `GET /api/conversations/:id/messages/` - Fetch messages for a conversation
- `POST /api/chat/` - Send a message and get AI response

## Project Structure

```
frontend/
├── src/
│   ├── App.jsx          # Main application component
│   ├── App.css          # App-specific styles
│   ├── index.css        # Global styles & design system
│   └── main.jsx         # Application entry point
├── public/              # Static assets
├── index.html           # HTML template
└── package.json         # Dependencies
```

## Design System

The app uses a comprehensive design system with:
- Custom CSS variables for theming
- Reusable utility classes
- Consistent spacing and typography
- Smooth transitions and animations

### Color Palette

- **Primary**: Deep purple gradient
- **Secondary**: Dark blue tones
- **Accent**: Vibrant purple, cyan, and pink
- **Background**: Rich dark theme

## Build for Production

To create a production build:

```bash
npm run build
```

The optimized files will be in the `dist/` directory.

## Browser Support

- Chrome (latest)
- Firefox (latest)
- Safari (latest)
- Edge (latest)

## Responsive Breakpoints

- Mobile: < 480px
- Tablet: < 768px
- Desktop: > 768px

## Future Enhancements

- [ ] User authentication
- [ ] File upload support
- [ ] Voice input
- [ ] Dark/Light theme toggle
- [ ] Export conversations
- [ ] Search functionality
- [ ] Message reactions
- [ ] Code syntax highlighting

## License

This project is part of the AI Chatbot application.
