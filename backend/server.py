"""
Project Zenith — Emergency Operations Platform (Unified Launcher)
Redirects to the production-ready FastAPI app in app/main.py.
"""
import sys
import os
import uvicorn

backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.config import settings

if __name__ == '__main__':
    print(f"Starting Project Zenith Server on http://localhost:{settings.APP_PORT}")
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.APP_PORT, reload=False)
