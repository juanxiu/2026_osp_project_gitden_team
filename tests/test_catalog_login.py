import unittest
from unittest.mock import patch


class MemoryUsers:
    def __init__(self):
        self.users = {}

    def user_exists(self, user_id):
        return user_id in self.users

    def insert_user(self, user_id, pw_hash, email, phone):
        if self.user_exists(user_id):
            return False
        self.users[user_id] = {"id": user_id, "pw": pw_hash, "signup_gift_pending": True}
        return True

    def claim_signup_gift(self, user_id):
        return self.users[user_id].pop("signup_gift_pending", False)

    def get_user(self, user_id):
        return self.users.get(user_id)


class CatalogLoginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The auth module normally opens Firebase while the Flask app is imported.
        with patch("database.DBhandler"), patch("review_db.ReviewDB"):
            from app import app
        cls.app = app

    def setUp(self):
        self.client = self.app.test_client()
        db = patch("routes.auth.DB", new=MemoryUsers())
        db.start()
        self.addCleanup(db.stop)
        self.credentials = {"id": "demo_member", "pw": "a-demo-password-123"}

    def register(self):
        response = self.client.post("/signup", data={
            **self.credentials, "pw_confirm": self.credentials["pw"], "email": "demo@example.test",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/login")

    def assert_session_response(self, user_id, href):
        response = self.client.get("/api/session")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"id": user_id, "href": href})
        self.assertTrue(response.cache_control.no_store)

    def test_catalog_and_old_page_links_reach_the_flask_forms(self):
        self.assertEqual(self.client.get("/product_list.html").location, "/")
        with self.client.get("/") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn('href="/login"', response.get_data(as_text=True))
        self.assertEqual(self.client.get("/templates/login.html").location, "/login")
        login = self.client.get("/login").get_data(as_text=True)
        self.assertIn('action="/login"', login)
        self.assertIn('href="/signup"', login)
        self.assertEqual(self.client.get("/signup.html").location, "/signup")
        signup = self.client.get("/signup").get_data(as_text=True)
        self.assertIn('action="/signup"', signup)

    def test_old_review_links_open_the_database_backed_forms(self):
        self.assertEqual(self.client.get("/review_write.html?product=linen").location, "/reg_review?product=linen")
        self.assertEqual(self.client.get("/review_list.html").location, "/reviews?product=flower-keyring&page=1")
        self.assertEqual(self.client.get("/review_list_2.html?product=vase").location, "/reviews?product=vase&page=2")

    def test_signup_login_and_logout(self):
        self.assert_session_response(None, "/login")
        self.register()
        failed = self.client.post("/login", data={**self.credentials, "pw": "wrong"})
        self.assertEqual(failed.status_code, 401)
        with self.client.session_transaction() as session:
            self.assertNotIn("id", session)
        login = self.client.post("/login", data=self.credentials)
        self.assertEqual(login.location, "/")
        with self.client.session_transaction() as session:
            self.assertEqual(session["id"], self.credentials["id"])
        self.assert_session_response(self.credentials["id"], "/logout")
        catalog = self.client.get("/")
        self.assertTrue(catalog.cache_control.no_store)
        self.assertIn('data-show-gift="yes"', catalog.get_data(as_text=True))
        self.assertIn('data-show-gift="no"', self.client.get("/").get_data(as_text=True))
        logout = self.client.get("/logout")
        self.assertEqual(logout.location, "/")
        with self.client.session_transaction() as session:
            self.assertNotIn("id", session)
        self.assert_session_response(None, "/login")
        other_browser = self.app.test_client()
        other_browser.post("/login", data=self.credentials)
        self.assertIn('data-show-gift="no"', other_browser.get("/").get_data(as_text=True))

    def test_login_uses_catalog_even_with_an_old_return_link(self):
        self.register()
        response = self.client.post("/login", data={**self.credentials, "next": "/roulette"})
        self.assertEqual(response.location, "/")
        self.assertEqual(self.client.get("/login?next=/roulette").location, "/")
