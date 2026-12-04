from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_hello():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message":"hello"}

def test_create_project_success():
    correct_content = {"title":"cat", "width":32, "height":32}
    correct = client.post("/projects",
                          json = correct_content)

    answer = correct.json()
    assert correct.status_code == 201
    assert ("cat", 32, 32) == (answer["title"], answer["width"], answer["height"])
    assert isinstance(answer["art_id"], int) and answer["art_id"] > 0
    

def test_create_project_negative_width():
    wrong_content = {"title":"cat", "width":-5, "height":32}
    wrong = client.post("/projects",
                        json = wrong_content)
    assert wrong.status_code == 422