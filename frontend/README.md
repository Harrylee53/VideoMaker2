# VideoMaker2 Web Interface

Modern React-based web interface for VideoMaker2.

## Features

- Professional, modern UI
- Dark/light theme support
- Tab navigation (Dashboard, Upload, Queue, Settings, Logs, Changelog, Diagnostics)
- Real-time updates via WebSocket
- Responsive design (desktop, tablet, mobile)

## Getting Started

### Prerequisites

- Node.js 14+ and npm

### Installation

```bash
cd frontend
npm install
```

### Configuration

Copy `.env.example` to `.env` and adjust if needed:

```bash
cp .env.example .env
```

### Development

Start the development server:

```bash
npm start
```

The app will open at [http://localhost:3000](http://localhost:3000)

### Build

Build for production:

```bash
npm run build
```

The optimized build will be in the `build/` directory.

## Project Structure

```
frontend/
├── public/              # Static files
├── src/
│   ├── api/            # API client modules
│   ├── components/     # Reusable components
│   ├── hooks/          # Custom React hooks
│   ├── pages/          # Page components
│   ├── styles/         # CSS files
│   └── utils/          # Utility functions
```

## API Integration

The frontend connects to the FastAPI backend at `http://localhost:8000` by default.

WebSocket connection for real-time updates at `ws://localhost:8000`.

## Theme System

The app supports dark and light themes. Theme preference is persisted to localStorage.

Toggle theme using the button in the navbar.
