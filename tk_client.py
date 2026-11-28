import os
import tkinter as tk
from datetime import date
from tkinter import messagebox, simpledialog, ttk

import requests

BASE = "https://fintrack.test:5000"
CA_FILE = r"C:\Users\Vinay\AppData\Local\mkcert\rootCA.pem"
CATEGORIES = ["Food", "Rent", "Travel", "Shopping", "Bills", "Other"]


def inr(n):
    return "Rs {:,.0f}".format(float(n or 0))


def shift_month(month, delta):
    y, m = map(int, month.split("-"))
    idx = y * 12 + (m - 1) + delta
    return "{}-{:02d}".format(idx // 12, idx % 12 + 1)


def new_session():
    session = requests.Session()
    if BASE.startswith("https") and os.path.exists(CA_FILE):
        session.verify = CA_FILE
    return session


class FinTrackApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FinTrack Desktop")
        self.geometry("760x520")
        self.session = new_session()
        self.month = date.today().strftime("%Y-%m")
        self.frame = None
        self.rows = {}
        self.show_login()

    def switch(self, frame):
        if self.frame is not None:
            self.frame.destroy()
        self.frame = frame
        self.frame.pack(fill="both", expand=True, padx=14, pady=14)

    def network_error(self, error):
        if isinstance(error, requests.exceptions.SSLError):
            messagebox.showerror(
                "Certificate problem",
                "The secure connection failed.\n\n"
                "Check that CA_FILE in tk_client.py points to rootCA.pem\n"
                "(run: mkcert -CAROOT) and that the file exists.")
        else:
            messagebox.showerror(
                "Server not running",
                "Start the server first:\n\n./venv/Scripts/python.exe app.py")

    def call(self, method, path, **kwargs):
        try:
            resp = self.session.request(method, BASE + path, timeout=8, **kwargs)
        except requests.ConnectionError as error:
            self.network_error(error)
            return None
        if resp.status_code == 401:
            messagebox.showwarning("Session ended", "Please log in again.")
            self.show_login()
            return None
        if resp.status_code >= 400:
            try:
                msg = resp.json().get("error", "Request failed")
            except ValueError:
                msg = "Request failed"
            messagebox.showerror("Error", msg)
            return None
        return resp

    def show_login(self):
        f = ttk.Frame(self)
        ttk.Label(f, text="FinTrack", font=("Segoe UI", 20, "bold")).pack(pady=(60, 4))
        ttk.Label(f, text="Log in to your account").pack(pady=(0, 14))

        self.user_var = tk.StringVar()
        self.pass_var = tk.StringVar()
        ttk.Label(f, text="Username").pack()
        ttk.Entry(f, textvariable=self.user_var, width=30).pack(pady=4)
        ttk.Label(f, text="Password").pack()
        pw = ttk.Entry(f, textvariable=self.pass_var, show="*", width=30)
        pw.pack(pady=4)
        pw.bind("<Return>", lambda e: self.login())

        ttk.Button(f, text="Login", command=self.login).pack(pady=12)
        self.switch(f)

    def login(self):
        data = {"username": self.user_var.get().strip(), "password": self.pass_var.get()}
        try:
            resp = self.session.post(BASE + "/login", data=data, timeout=8)
        except requests.ConnectionError as error:
            self.network_error(error)
            return
        if resp.url.rstrip("/").endswith("/dashboard"):
            self.show_main()
        else:
            messagebox.showerror("Login failed", "Wrong username or password")

    def show_main(self):
        f = ttk.Frame(self)

        top = ttk.Frame(f)
        top.pack(fill="x")
        self.title_var = tk.StringVar()
        ttk.Label(top, textvariable=self.title_var, font=("Segoe UI", 14, "bold")).pack(side="left")
        ttk.Button(top, text="Logout", command=self.logout).pack(side="right")
        ttk.Button(top, text="Set budget", command=self.set_budget).pack(side="right", padx=6)
        ttk.Button(top, text="Last month", command=lambda: self.go_month(-1)).pack(side="right", padx=6)
        ttk.Button(top, text="This month", command=lambda: self.go_month(0)).pack(side="right")

        self.warn_var = tk.StringVar()
        tk.Label(f, textvariable=self.warn_var, fg="#b42318", anchor="w").pack(fill="x", pady=(8, 0))

        box = ttk.LabelFrame(f, text="Summary", padding=10)
        box.pack(fill="x", pady=8)
        self.stat = {}
        for i, key in enumerate(["Spent", "Per day", "Entries", "Highest", "Forecast", "Budget"]):
            ttk.Label(box, text=key).grid(row=0, column=i, padx=12)
            self.stat[key] = tk.StringVar(value="-")
            ttk.Label(box, textvariable=self.stat[key],
                      font=("Segoe UI", 11, "bold")).grid(row=1, column=i, padx=12)

        self.cat_var = tk.StringVar()
        ttk.Label(f, textvariable=self.cat_var, foreground="#555").pack(anchor="w")

        cols = ("date", "note", "category", "amount")
        self.tree = ttk.Treeview(f, columns=cols, show="headings", height=11)
        for c, w in zip(cols, (110, 280, 120, 110)):
            self.tree.heading(c, text=c.capitalize())
            self.tree.column(c, width=w, anchor="e" if c == "amount" else "w")
        self.tree.pack(fill="both", expand=True, pady=8)

        bar = ttk.Frame(f)
        bar.pack(fill="x")
        ttk.Button(bar, text="+ Add expense", command=lambda: self.expense_dialog()).pack(side="left")
        ttk.Button(bar, text="Edit", command=self.edit_selected).pack(side="left", padx=6)
        ttk.Button(bar, text="Delete", command=self.delete_selected).pack(side="left")

        self.switch(f)
        self.refresh()

    def go_month(self, delta):
        self.month = shift_month(date.today().strftime("%Y-%m"), delta)
        self.refresh()

    def refresh(self):
        self.title_var.set("Dashboard - " + self.month)
        s = self.call("GET", "/api/summary", params={"month": self.month})
        e = self.call("GET", "/api/expenses", params={"month": self.month})
        if s is None or e is None:
            return
        s, rows = s.json(), e.json()

        self.stat["Spent"].set(inr(s["total"]))
        self.stat["Per day"].set(inr(s["per_day"]))
        self.stat["Entries"].set(s["count"])
        self.stat["Highest"].set(inr(s["highest"]))
        self.stat["Forecast"].set(inr(s["forecast"]))
        budget = s.get("budget") or 0
        self.stat["Budget"].set(inr(budget) if budget else "Not set")

        if budget and s["total"] > budget:
            self.warn_var.set("Over budget by " + inr(s["total"] - budget))
        elif budget and s["forecast"] > budget:
            self.warn_var.set("Forecast {} may exceed your budget".format(inr(s["forecast"])))
        else:
            self.warn_var.set("")

        total = sum(s["by_category"].values()) or 1
        self.cat_var.set("By category:  " + "   ".join(
            "{} {}%".format(k, round(v / total * 100)) for k, v in s["by_category"].items()))

        self.tree.delete(*self.tree.get_children())
        self.rows = {str(r["id"]): r for r in rows}
        for r in rows:
            self.tree.insert("", "end", iid=str(r["id"]),
                             values=(r["date"], r["note"] or "-", r["category"], inr(r["amount"])))

    def selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select a row", "Click an expense in the table first.")
            return None
        return self.rows[sel[0]]

    def edit_selected(self):
        r = self.selected()
        if r:
            self.expense_dialog(r)

    def delete_selected(self):
        r = self.selected()
        if r and messagebox.askyesno("Delete", "Delete this expense?"):
            if self.call("DELETE", "/api/expenses/{}".format(r["id"])):
                self.refresh()

    def set_budget(self):
        v = simpledialog.askfloat("Budget", "Monthly budget in Rs (0 to clear):",
                                  parent=self, minvalue=0)
        if v is not None and self.call("POST", "/api/budget",
                                       json={"month": self.month, "amount": v}):
            self.refresh()

    def logout(self):
        self.call("GET", "/logout")
        self.session = new_session()
        self.show_login()

    def expense_dialog(self, expense=None):
        win = tk.Toplevel(self)
        win.title("Edit expense" if expense else "Add expense")
        win.transient(self)
        win.grab_set()

        amount = tk.StringVar(value=str(expense["amount"]) if expense else "")
        category = tk.StringVar(value=expense["category"] if expense else CATEGORIES[0])
        day = tk.StringVar(value=expense["date"] if expense else date.today().isoformat())
        note = tk.StringVar(value=expense["note"] if expense else "")

        body = ttk.Frame(win, padding=16)
        body.pack()
        ttk.Label(body, text="Amount (Rs)").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(body, textvariable=amount, width=26).grid(row=0, column=1)
        ttk.Label(body, text="Category").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Combobox(body, textvariable=category, values=CATEGORIES,
                     state="readonly", width=23).grid(row=1, column=1)
        ttk.Label(body, text="Date (YYYY-MM-DD)").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(body, textvariable=day, width=26).grid(row=2, column=1)
        ttk.Label(body, text="Note").grid(row=3, column=0, sticky="w", pady=4)
        ttk.Entry(body, textvariable=note, width=26).grid(row=3, column=1)

        def save():
            try:
                amt = float(amount.get())
            except ValueError:
                messagebox.showerror("Error", "Amount must be a number", parent=win)
                return
            payload = {"amount": amt, "category": category.get(),
                       "date": day.get().strip(), "note": note.get().strip()}
            if expense:
                resp = self.call("PUT", "/api/expenses/{}".format(expense["id"]), json=payload)
            else:
                resp = self.call("POST", "/api/expenses", json=payload)
            if resp:
                self.month = payload["date"][:7]
                win.destroy()
                self.refresh()

        buttons = ttk.Frame(body)
        buttons.grid(row=4, column=0, columnspan=2, pady=(12, 0), sticky="e")
        ttk.Button(buttons, text="Cancel", command=win.destroy).pack(side="left", padx=6)
        ttk.Button(buttons,