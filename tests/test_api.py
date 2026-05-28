import json

from backend.app import app


def test_health_check():
    client = app.test_client()
    response = client.get('/api/health')
    assert response.status_code == 200
    assert response.get_json() == {'status': 'ok'}


def test_location_missing_fields():
    client = app.test_client()
    response = client.post('/api/location', json={})
    assert response.status_code == 400
    assert response.get_json()['error'] == 'latitude and longitude are required'
