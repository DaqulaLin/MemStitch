import uvicorn
import os
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from context_stitcher.gateway import app

# Resolve the absolute path to the dashboard files
current_dir = os.path.dirname(os.path.abspath(__file__))
dashboard_dir = os.path.join(current_dir, "context_stitcher", "dashboard")

# Mount static files to serve index.html and app.js under /dashboard
app.mount("/dashboard", StaticFiles(directory=dashboard_dir), name="dashboard")

# Redirect root path (http://localhost:8000/) directly to the visual dashboard
@app.get("/")
async def redirect_to_dashboard():
    return RedirectResponse(url="/dashboard/index.html")

if __name__ == "__main__":
    print("==========================================================")
    print("      CONTEXT-STITCHER: ZERO-COPY CONTEXT GATEWAY        ")
    print("==========================================================")
    print("  -> Visual Dashboard: http://localhost:8000/            ")
    print("  -> FastAPI Swagger:  http://localhost:8000/docs        ")
    print("==========================================================")
    uvicorn.run("run:app", host="0.0.0.0", port=8000, reload=True)
