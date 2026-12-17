import pytest
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture(scope='module')
def client():
    with TestClient(app) as test_client:
        auth = test_client.post('/api/auth/login', json={'username': 'quickdock_test_user', 'password': 'TestPassword123'})
        assert auth.status_code == 200
        test_client.headers.update({'Authorization': f"Bearer {auth.json()['access_token']}"})
        yield test_client

def test_health(client):
    assert client.get('/api/health').json()['status'] == 'ok'

def test_task_crud(client):
    r = client.post('/api/tasks', json={'title':'API test task','priority':'High','category':'Learning','recurrence':'None','status':'Todo'})
    assert r.status_code == 201
    task = r.json()
    assert task['title'] == 'API test task'
    assert client.post(f"/api/tasks/{task['id']}/toggle").status_code == 200
    assert client.delete(f"/api/tasks/{task['id']}").json()['deleted'] is True

def test_note_crud(client):
    r = client.post('/api/notes', json={'title':'Test note','content':'Keep this note'})
    assert r.status_code == 201
    note = r.json()
    assert client.get('/api/notes').status_code == 200
    assert client.delete(f"/api/notes/{note['id']}").json()['deleted'] is True

def test_snippet_and_link(client):
    s = client.post('/api/snippets', json={'title':'hello','language':'python','code':'print("hello")'})
    assert s.status_code == 201
    assert client.delete(f"/api/snippets/{s.json()['id']}").status_code == 200
    l = client.post('/api/links', json={'title':'Docs','url':'https://docs.python.org','category':'Docs'})
    assert l.status_code == 201
    assert client.delete(f"/api/links/{l.json()['id']}").status_code == 200

def test_backup_restore_roundtrip(client):
    import io, zipfile
    client.post('/api/tasks', json={'title':'backup task','priority':'Medium','category':'Work','recurrence':'None','status':'Todo'})
    backup = client.get('/api/backup')
    assert backup.status_code == 200
    restored = client.post('/api/restore', files={'file':('quickdock-backup.zip',backup.content,'application/zip')})
    assert restored.status_code == 200
    assert restored.json()['restored'] is True
    assert any(t['title']=='backup task' for t in client.get('/api/tasks').json())


def test_authentication_and_user_isolation():
    import uuid
    suffix = uuid.uuid4().hex[:10]
    user_one = f'isolation_{suffix}'
    user_two = f'other_{suffix}'
    with TestClient(app) as c:
        first = c.post('/api/auth/login', json={'username': user_one, 'password': 'Password123'})
        assert first.status_code == 200
        assert first.json()['created'] is True
        h1 = {'Authorization': f"Bearer {first.json()['access_token']}"}
        assert c.post('/api/tasks', headers=h1, json={'title': 'private task'}).status_code == 201
        again = c.post('/api/auth/login', json={'username': user_one, 'password': 'Password123'})
        assert again.status_code == 200 and again.json()['created'] is False
        wrong = c.post('/api/auth/login', json={'username': user_one, 'password': 'WrongPassword'})
        assert wrong.status_code == 401
        second = c.post('/api/auth/login', json={'username': user_two, 'password': 'Password123'})
        h2 = {'Authorization': f"Bearer {second.json()['access_token']}"}
        assert c.get('/api/tasks', headers=h2).json() == []
        assert c.get('/api/tasks', headers=h1).json()[0]['title'] == 'private task'
        assert c.get('/api/tasks').status_code == 401

def test_custom_panel_colors_and_note_severity(client):
    task = client.post('/api/tasks', json={
        'title': 'Custom colour task', 'priority': 'High', 'color': '#EF4444'
    })
    assert task.status_code == 201
    assert task.json()['color'] == '#EF4444'
    note = client.post('/api/notes', json={
        'title': 'Critical note', 'content': 'Review immediately',
        'severity': 'Critical', 'color': '#A855F7'
    })
    assert note.status_code == 201
    assert note.json()['severity'] == 'Critical'
    assert note.json()['color'] == '#A855F7'
    updated = client.patch(f"/api/notes/{note.json()['id']}", json={
        'title': 'Critical note', 'content': 'Updated', 'severity': 'High',
        'color': '#06B6D4', 'environment': 'Work'
    })
    assert updated.status_code == 200
    assert updated.json()['severity'] == 'High'
    assert updated.json()['color'] == '#06B6D4'
    client.delete(f"/api/tasks/{task.json()['id']}")
    client.delete(f"/api/notes/{note.json()['id']}")
