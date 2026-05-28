# Architecture

This project is designed as a simple web application scaffold for live safety tracking in India.

- `backend/`: Flask API and service layers
- `frontend/`: Static web UI and templates
- `data/`: Raw and processed files used to build safety models
- `models/`: Serialized model artifacts and configuration
- `scripts/`: Data preparation and local utility scripts
- `tests/`: Unit and integration tests

## Flow

1. Browser requests the frontend page.
2. JavaScript asks the browser for location permission.
3. Location coordinates are posted to `/api/location`.
4. Backend computes a safety score and returns it.
