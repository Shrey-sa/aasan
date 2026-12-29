import httpx2
import pytest
from fastapi import FastAPI
from pydantic import BaseModel, Field

from aasan.shared.errors import AppError


class Order(BaseModel):
    quantity: int = Field(le=6)
    password: str = Field(min_length=20)


@pytest.fixture(autouse=True)
def routes(app: FastAPI) -> None:
    @app.get("/known")
    async def known() -> None:
        raise AppError("seat_taken", 409, "Someone else has this seat.", {"seat": "Taken"})

    @app.get("/unexpected")
    async def unexpected() -> None:
        raise RuntimeError("password is hunter2")

    @app.post("/orders")
    async def orders(order: Order) -> None: ...


async def test_known_error_uses_standard_shape(client: httpx2.AsyncClient) -> None:
    response = await client.get("/known", headers={"X-Request-ID": "abc-123"})

    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "seat_taken",
            "message": "Someone else has this seat.",
            "request_id": "abc-123",
            "fields": {"seat": "Taken"},
        }
    }


async def test_unexpected_error_hides_details(client: httpx2.AsyncClient) -> None:
    response = await client.get("/unexpected", headers={"X-Request-ID": "abc-123"})

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "abc-123"
    assert response.json() == {
        "error": {
            "code": "internal_error",
            "message": "Something went wrong on our side. Please try again.",
            "request_id": "abc-123",
        }
    }


async def test_invalid_input_names_fields_without_echoing_values(
    client: httpx2.AsyncClient,
) -> None:
    response = await client.post("/orders", json={"quantity": 9, "password": "hunter2"})

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "invalid_input"
    assert set(error["fields"]) == {"quantity", "password"}
    assert "hunter2" not in response.text


async def test_broken_json_is_invalid_input(client: httpx2.AsyncClient) -> None:
    response = await client.post(
        "/orders", content="{oops", headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert set(response.json()["error"]["fields"]) == {"body"}


async def test_unknown_page_and_method_use_standard_shape(client: httpx2.AsyncClient) -> None:
    missing = await client.get("/nowhere")
    wrong_method = await client.delete("/known")

    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "not_found")
    assert (wrong_method.status_code, wrong_method.json()["error"]["code"]) == (
        405,
        "method_not_allowed",
    )
    assert "GET" in wrong_method.headers["Allow"]
