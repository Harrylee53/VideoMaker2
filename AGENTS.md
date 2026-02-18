# AGENTS.md

Guidelines and commands for developers working on RedditVideoMakerBot.

---

## 1. Build/Lint/Test Commands

### Web Interface (React Frontend)

```bash
cd frontend/
npm install
npm start
npm run build
npm test
npm test -- --watchAll=false
npm test -- filename.test.js
```

### Python Backend

```bash
python -m pytest
python -m pytest tests/
python -m pytest tests/config/
python -m pytest tests/test_paths.py
python -m pytest tests/test_paths.py::test_function_name
python -m pytest -m "not slow"
python -m pytest -m integration
```

### Build Executable

```bash
python build.py
python build_executable.py
```

### Linting

```bash
python -m pylint src/
cd frontend && npm run lint
```

---

## 2. Code Style Guidelines

### Python Style

- Follow PEP 8 with 100 character line limit
- Use type hints where beneficial (from typing import)
- snake_case for functions/variables, PascalCase for classes
- Use docstrings for all public functions/classes
- Import order: stdlib, third-party, local modules
- Use f-strings for string formatting
- Handle exceptions with specific exception types, avoid bare except

### JavaScript/React Style

- Use functional components with hooks (useState, useEffect, etc.)
- Use const/let instead of var
- Use ES6+ syntax: arrow functions, destructuring, spread operator
- camelCase for variables/functions, PascalCase for component names
- Use PropTypes or TypeScript for prop validation
- Use CSS modules or styled-components approach
- Follow existing patterns in src/components/ and src/pages/

---

## 3. Project Structure

```
RedditVideoMakerBotV0.4/
├── frontend/src/          # React components, pages, hooks, api
├── backend/               # FastAPI: app.py, routes/, services/, models/
├── config/                # TOML configs: App.toml, TTSConfig.toml, templates/
├── tests/                 # Python tests
├── uploads/               # Platform adapters: youtube, tiktok, instagram, facebook
├── main.py                # CLI entry point
├── GUInew_optimized.py    # Tkinter GUI
└── build.py               # Build script
```

---

## 4. Key Files

| File | Description |
|------|-------------|
| main.py | CLI entry point |
| GUInew_optimized.py | Tkinter GUI |
| backend/app.py | FastAPI application |
| frontend/src/App.js | React main component |
| config/manager.py | ConfigManager for TOML |
| config.toml | Main configuration |
| build.py / build_executable.py | Build standalone .exe |

---

## 5. Configuration

- TOML files in config/ directory
- Modular: config/App.toml, config/TTSConfig.toml, etc.
- Templates in config/templates/

```python
from config.manager import ConfigManager
config = ConfigManager()
app_config = config.get_config("App")
```

---

## 6. Error Handling

### Python

```python
import logging
logger = logging.getLogger(__name__)

try:
    result = some_function()
except FileNotFoundError as e:
    logger.error(f"Required file not found: {e}")
    raise
except ValueError as e:
    logger.warning(f"Invalid value: {e}")
    raise
```

### JavaScript

```javascript
try {
  const data = await fetchData();
  setData(data);
} catch (error) {
  console.error('Failed to fetch data:', error);
  setError('Failed to load data. Please try again.');
}
```

---

## 7. Testing Guidelines

- Python tests: tests/ directory, test_*.py naming
- Use pytest fixtures for setup/teardown
- Mark slow tests with @pytest.mark.slow
- Mark integration tests with @pytest.mark.integration
- React tests: frontend/src/__tests__/, *.test.js or *.test.jsx
- Use React Testing Library for component testing
