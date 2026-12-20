import asyncio
from copy import deepcopy
from urllib.parse import quote

import httpx
import pytest

from src.app import activities, app


@pytest.fixture
def reset_activities():
    original_activities = deepcopy(activities)
    yield
    activities.clear()
    activities.update(original_activities)


async def request(method: str, path: str, **kwargs) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        follow_redirects=False,
    ) as client:
        return await client.request(method, path, **kwargs)


def activity_signup_path(activity_name: str) -> str:
    return f"/activities/{quote(activity_name, safe='')}/signup"


def test_root_redirects_to_static_index(reset_activities):
    # Arrange
    path = "/"

    # Act
    response = asyncio.run(request("GET", path))

    # Assert
    assert response.status_code == 307
    assert response.headers["location"] == "/static/index.html"


def test_static_index_serves_page(reset_activities):
    # Arrange
    path = "/static/index.html"

    # Act
    response = asyncio.run(request("GET", path))

    # Assert
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")


def test_get_activities_returns_activity_data(reset_activities):
    # Arrange
    path = "/activities"

    # Act
    response = asyncio.run(request("GET", path))

    # Assert
    assert response.status_code == 200
    result = response.json()
    assert result["Chess Club"]["participants"] == [
        "michael@mergington.edu",
        "daniel@mergington.edu",
    ]
    assert result["Chess Club"]["max_participants"] == 12


def test_signup_adds_student_to_activity(reset_activities):
    # Arrange
    email = "student@mergington.edu"
    path = activity_signup_path("Soccer Team")

    # Act
    response = asyncio.run(
        request(
            "POST",
            path,
            params={"email": email},
        )
    )

    # Assert
    assert response.status_code == 200
    assert response.json() == {"message": f"Signed up {email} for Soccer Team"}
    assert email in activities["Soccer Team"]["participants"]


def test_signup_returns_not_found_for_unknown_activity(reset_activities):
    # Arrange
    path = activity_signup_path("Unknown Activity")

    # Act
    response = asyncio.run(
        request(
            "POST",
            path,
            params={"email": "student@mergington.edu"},
        )
    )

    # Assert
    assert response.status_code == 404
    assert response.json() == {"detail": "Activity not found"}


def test_signup_rejects_student_already_registered(reset_activities):
    # Arrange
    path = activity_signup_path("Chess Club")
    email = "michael@mergington.edu"

    # Act
    response = asyncio.run(
        request(
            "POST",
            path,
            params={"email": email},
        )
    )

    # Assert
    assert response.status_code == 400
    assert response.json() == {
        "detail": "Student is already signed up for this activity"
    }


def test_unregister_removes_student_from_activity(reset_activities):
    # Arrange
    email = "michael@mergington.edu"
    path = activity_signup_path("Chess Club")

    # Act
    response = asyncio.run(
        request(
            "DELETE",
            path,
            params={"email": email},
        )
    )

    # Assert
    assert response.status_code == 200
    assert response.json() == {"message": f"Unregistered {email} from Chess Club"}
    assert email not in activities["Chess Club"]["participants"]


def test_unregister_returns_not_found_for_unknown_activity(reset_activities):
    # Arrange
    path = activity_signup_path("Unknown Activity")

    # Act
    response = asyncio.run(
        request(
            "DELETE",
            path,
            params={"email": "student@mergington.edu"},
        )
    )

    # Assert
    assert response.status_code == 404
    assert response.json() == {"detail": "Activity not found"}


def test_unregister_rejects_student_not_registered(reset_activities):
    # Arrange
    path = activity_signup_path("Chess Club")

    # Act
    response = asyncio.run(
        request(
            "DELETE",
            path,
            params={"email": "student@mergington.edu"},
        )
    )

    # Assert
    assert response.status_code == 404
    assert response.json() == {
        "detail": "Student is not signed up for this activity"
    }
