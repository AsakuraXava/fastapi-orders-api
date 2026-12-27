import os
import uuid
import httpx

BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")


def assert_status(resp: httpx.Response, expected: int, step: str) -> None:
    if resp.status_code != expected:
        raise AssertionError(f"{step}: ожидался {expected}, получен {resp.status_code} -> {resp.text}")


def main() -> None:
    suffix = uuid.uuid4().hex[:8]
    email = f"ada_{suffix}@example.com"
    password = "secret_password_123"

    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        r = client.post(
            "/register",
            json={"email": email, "password": password, "full_name": "Ada Lovelace"},
        )
        assert_status(r, 201, "register")
        user = r.json()

        r = client.post(
            "/register",
            json={"email": email, "password": password, "full_name": "Ada Lovelace"},
        )
        assert_status(r, 409, "duplicate register")

        r = client.post("/token", data={"username": email, "password": password})
        assert_status(r, 200, "token")
        headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

        r = client.get("/me", headers=headers)
        assert_status(r, 200, "me")

        r = client.get("/orders")
        assert_status(r, 401, "orders without auth")

        r = client.get("/products", headers=headers)
        assert_status(r, 200, "products")
        products = r.json()
        if not products:
            raise RuntimeError("В БД нет товаров — примените seed.sql")
        product_id = products[0]["id"]

        r = client.post("/orders", json={"product_id": 999_999, "quantity": 1}, headers=headers)
        assert_status(r, 400, "order invalid product")

        r = client.post("/orders", json={"product_id": product_id, "quantity": 2}, headers=headers)
        assert_status(r, 201, "create order")
        order_id = r.json()["id"]

        r = client.get(
            "/orders",
            params={"skip": 0, "limit": 10, "status": "pending", "product_id": product_id},
            headers=headers,
        )
        assert_status(r, 200, "list orders")

        r = client.patch(f"/orders/{order_id}", json={"status": "confirmed"}, headers=headers)
        assert_status(r, 200, "patch order")

        print(f"OK: user_id={user['id']}, order_id={order_id}")


if __name__ == "__main__":
    main()
