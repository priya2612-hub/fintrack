import unittest
import uuid
from datetime import date

from app import app
from models import Budget, Expense, User, db


class ApiTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()
        self.username = "test_" + uuid.uuid4().hex[:8]
        # register a throwaway user (this also logs them in)
        self.client.post("/register", data={
            "username": self.username, "password": "secret123"})
        self.today = date.today().isoformat()

    def tearDown(self):
        # remove the throwaway user and their data from the real database
        with app.app_context():
            user = User.query.filter_by(username=self.username).first()
            if user:
                Expense.query.filter_by(user_id=user.id).delete()
                Budget.query.filter_by(user_id=user.id).delete()
                db.session.delete(user)
                db.session.commit()

    def add(self, amount=100, category="Food", note="test"):
        return self.client.post("/api/expenses", json={
            "amount": amount, "category": category,
            "date": self.today, "note": note})

    def test_api_requires_login(self):
        anonymous = app.test_client()
        self.assertEqual(anonymous.get("/api/expenses").status_code, 401)

    def test_add_and_list_expense(self):
        resp = self.add(250, "Travel", "bus")
        self.assertEqual(resp.status_code, 201)
        rows = self.client.get("/api/expenses").get_json()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["amount"], 250)
        self.assertEqual(rows[0]["category"], "Travel")

    def test_rejects_bad_amount(self):
        self.assertEqual(self.add(-5).status_code, 400)
        self.assertEqual(self.add(0).status_code, 400)

    def test_rejects_bad_category(self):
        self.assertEqual(self.add(50, "Nonsense").status_code, 400)

    def test_edit_expense(self):
        expense_id = self.add(100).get_json()["id"]
        resp = self.client.put("/api/expenses/%d" % expense_id, json={
            "amount": 175, "category": "Bills",
            "date": self.today, "note": "edited"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["amount"], 175)

    def test_delete_expense(self):
        expense_id = self.add(100).get_json()["id"]
        self.assertEqual(self.client.delete("/api/expenses/%d" % expense_id).status_code, 200)
        self.assertEqual(self.client.get("/api/expenses").get_json(), [])

    def test_summary_totals(self):
        self.add(100, "Food")
        self.add(300, "Rent")
        s = self.client.get("/api/summary").get_json()
        self.assertEqual(s["total"], 400)
        self.assertEqual(s["count"], 2)
        self.assertEqual(s["highest"], 300)
        self.assertEqual(s["by_category"], {"Food": 100, "Rent": 300})
        self.assertEqual(len(s["trend"]), 6)

    def test_budget_is_saved(self):
        month = date.today().strftime("%Y-%m")
        resp = self.client.post("/api/budget", json={"month": month, "amount": 5000})
        self.assertEqual(resp.status_code, 200)
        s = self.client.get("/api/summary").get_json()
        self.assertEqual(s["budget"], 5000)

    def test_cannot_touch_other_users_expense(self):
        expense_id = self.add(100).get_json()["id"]
        other = app.test_client()
        name = "test_" + uuid.uuid4().hex[:8]
        other.post("/register", data={"username": name, "password": "secret123"})
        try:
            self.assertEqual(other.delete("/api/expenses/%d" % expense_id).status_code, 404)
        finally:
            with app.app_context():
                user = User.query.filter_by(username=name).first()
                if user:
                    db.session.delete(user)
                    db.session.commit()


if __name__ == "__main__":
    unittest.main()
