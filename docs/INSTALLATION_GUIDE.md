# Installation

From the project root in PowerShell, use the existing Python environment.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

For a fresh checkout with 64-bit Python 3.14, run `py -3.14 -m venv .venv` and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Browser tests also require the development requirements and a compatible Chrome installation. See [deployment](DEPLOYMENT_GUIDE.md) for container commands. [Storefront](http://127.0.0.1:8000/) · [Admin](http://127.0.0.1:8000/admin).
