# Reddit Video Maker Bot - FastAPI Backend

This backend provides a REST API and WebSocket interface as an alternative to the tkinter GUI.

## Architecture

```
backend/
├── app.py              # FastAPI application entry point
├── main.py             # Startup and configuration
├── requirements.txt    # Backend dependencies
├── .env.example        # Environment variables template
├── api/
│   ├── routes/         # API endpoint definitions
│   │   ├── videos.py       # Video CRUD endpoints
│   │   ├── upload.py       # Upload queue management
│   │   ├── config.py       # Configuration endpoints
│   │   ├── diagnostics.py  # System diagnostics
│   │   ├── logs.py         # Log retrieval
│   │   └── ws.py           # WebSocket handlers
│   └── models/         # Pydantic data models
│       ├── video.py        # Video data models
│       ├── upload.py       # Upload queue models
│       └── config.py       # Config models
├── services/           # Business logic layer
│   ├── video_service.py    # Video operations
│   ├── upload_service.py   # Upload workflow wrapper
│   ├── config_service.py   # Config management
│   ├── diagnostics_service.py
│   └── logs_service.py
└── utils/
    └── websocket_manager.py  # WebSocket broadcast system
```

## Installation

1. Install backend dependencies:
```bash
pip install -r backend/requirements.txt
```

2. Copy environment template (optional):
```bash
cp backend/.env.example backend/.env
```

3. Edit `.env` to customize settings (optional)

## Usage

### Via Launcher (Recommended)
```bash
python launcher.py
# Select option 2 for FastAPI backend
```

### Direct Start
```bash
python -m backend.main
```

Or:
```bash
cd backend
python main.py
```

## API Documentation

Once started, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/openapi.json

## Endpoints

### Videos
- `GET /api/v1/videos` - List all videos
- `GET /api/v1/videos/{video_id}` - Get video details
- `POST /api/v1/videos` - Create/import video
- `PATCH /api/v1/videos/{video_id}` - Update video settings
- `DELETE /api/v1/videos/{video_id}` - Delete video
- `POST /api/v1/videos/{video_id}/generate` - Trigger video generation

### Uploads
- `GET /api/v1/uploads/queue` - List upload queue
- `POST /api/v1/uploads/start` - Start upload process
- `POST /api/v1/uploads/{upload_id}/cancel` - Cancel upload
- `POST /api/v1/uploads/{upload_id}/retry` - Retry failed upload

### Configuration
- `GET /api/v1/config` - Get current config
- `PATCH /api/v1/config` - Update config
- `POST /api/v1/credentials/{platform}` - Set platform credentials
- `GET /api/v1/credentials` - Check which credentials are configured

### Diagnostics
- `GET /api/v1/diagnostics` - Run full diagnostics
- `GET /api/v1/system-info` - Get system information

### Logs
- `GET /api/v1/logs` - Get recent logs
- `GET /api/v1/logs?level=error` - Filter by level

### WebSocket
- `WebSocket /ws/status` - Subscribe to upload/video status updates
- `WebSocket /ws/logs` - Subscribe to real-time logs

### Health Check
- `GET /api/health` - Health check endpoint

## Environment Variables

Create a `.env` file in the `backend/` directory:

```env
API_HOST=127.0.0.1
API_PORT=8000
ENVIRONMENT=development
LOG_LEVEL=INFO
FRONTEND_URL=http://localhost:3000
```

## Development

### Running with Hot Reload
The server automatically reloads on code changes in development mode:
```bash
ENVIRONMENT=development python -m backend.main
```

### Testing API Endpoints
Use curl, Postman, or the Swagger UI at `/docs`:

```bash
# Health check
curl http://localhost:8000/api/health

# List videos
curl http://localhost:8000/api/v1/videos

# Get config
curl http://localhost:8000/api/v1/config
```

## Design Principles

1. **Non-Destructive**: This backend does not modify any existing code
2. **Service Layer**: All business logic is in the `services/` layer
3. **Existing Module Reuse**: Services import and wrap existing modules from the parent directory
4. **Async-First**: All endpoints are async for better performance
5. **Type Safety**: Pydantic models ensure data validation

## Coexistence with tkinter GUI

- The FastAPI backend and tkinter GUI are completely independent
- They can be run simultaneously on different ports
- Both interfaces interact with the same underlying modules
- No conflicts or data corruption should occur

## Future Enhancements

- [ ] React frontend (Phase 2)
- [ ] WebSocket-based progress tracking
- [ ] Video preview streaming
- [ ] Batch operations
- [ ] Job scheduling
- [ ] User authentication (multi-user support)
