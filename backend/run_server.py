"""
Project Zenith — Emergency Operations Platform Server Launcher
Port: 3000
"""
import sys
import os
import uvicorn

# Add backend directory to sys.path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.config import settings

if __name__ == "__main__":
    print("======================================================================")
    print(f"   PROJECT ZENITH — EMERGENCY OPERATIONS PLATFORM ACTIVE ON PORT {settings.APP_PORT}")
    print(f"   Environment: {settings.APP_ENV} | Host: {settings.APP_HOST}")
    print("======================================================================")
    uvicorn.run("app.main:app", host=settings.APP_HOST, port=settings.APP_PORT, reload=False)
