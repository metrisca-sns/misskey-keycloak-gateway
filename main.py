import pkgutil
import services
from services.core import http as app

for _, name, _ in pkgutil.iter_modules(services.__path__):
    __import__(f"services.{name}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=3000)