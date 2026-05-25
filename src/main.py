import uvicorn
from .api.routes import app
from .models.database import init_db
from .utils.logging import setup_logging

logger = setup_logging()

def startup():
    """Initialize database and start server"""
    logger.info("Initializing database...")
    init_db()
    logger.info("Starting API server...")

if __name__ == "__main__":
    startup()
    uvicorn.run(app, host="0.0.0.0", port=8000)