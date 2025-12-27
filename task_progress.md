# Fix Pylance Warning in backend/main.py

## Task Overview
Fix the Pylance warning: "app" is not defined (Line 114) in backend/main.py

## Steps Required
- [x] Investigate the current codebase structure to understand where the FastAPI app should be defined
- [x] Check if backend/app.py exists and contains the app instance
- [ ] Fix the app definition/import issue in backend/main.py
- [ ] Verify the fix resolves the Pylance warning

## Problem Analysis
The code at line 114 has:
```python
@app.get("/")
async def serve_frontend():
    return FileResponse(FRONTEND_DIR / "index.html")
```

But the `app` variable is not defined in this file. The uvicorn config references "backend.app:app", suggesting the app should be imported from backend/app.py.

## Solution Found
In `backend/app.py`, there's already a complete FastAPI app defined with the `app` variable, and it already has the frontend serving route. The issue is that there's a duplicate route definition in `main.py` that conflicts with the one in `app.py`. The solution is to remove the duplicate route definition from `backend/main.py`.
