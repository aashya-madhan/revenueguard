"""
Authentication Blueprint
Routes: /signup  /login  /logout
"""
from __future__ import annotations
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session
)
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from app.db import query_one, execute
from app.models import User

bp = Blueprint("auth", __name__)


# ── helpers ──────────────────────────────────────────────────────────────────

def _validate_password(pw: str) -> str | None:
    """Return an error message or None if password is acceptable."""
    if len(pw) < 8:
        return "Password must be at least 8 characters."
    return None


# ── SIGNUP ────────────────────────────────────────────────────────────────────
@bp.get("/signup")
def signup_get():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    return render_template("signup.html")


@bp.post("/signup")
def signup_post():
    full_name    = request.form.get("full_name",    "").strip()
    company_name = request.form.get("company_name", "").strip()
    email        = request.form.get("email",        "").strip().lower()
    password     = request.form.get("password",     "")
    confirm      = request.form.get("confirm",      "")

    # ── validation ──────────────────────────────────────
    errors = []
    if not full_name:
        errors.append("Full name is required.")
    if not email or "@" not in email:
        errors.append("A valid email address is required.")
    if not password:
        errors.append("Password is required.")
    elif password != confirm:
        errors.append("Passwords do not match.")
    else:
        pw_err = _validate_password(password)
        if pw_err:
            errors.append(pw_err)

    if errors:
        for e in errors:
            flash(e, "error")
        return render_template(
            "signup.html",
            full_name=full_name,
            company_name=company_name,
            email=email,
        )

    # ── check duplicate email ────────────────────────────
    if User.get_by_email(email):
        flash("An account with that email already exists.", "error")
        return render_template("signup.html", email=email,
                               full_name=full_name, company_name=company_name)

    # ── create user ──────────────────────────────────────
    pw_hash = generate_password_hash(password)
    new_user = query_one(
        """
        INSERT INTO users (full_name, email, password_hash, company_name)
        VALUES (%s, %s, %s, %s)
        RETURNING *
        """,
        (full_name, email, pw_hash, company_name or None),
    )
    user = User(new_user)
    login_user(user, remember=False)
    flash(f"Welcome, {user.full_name}! Your account is ready.", "success")
    return redirect(url_for("main.index"))


# ── LOGIN ─────────────────────────────────────────────────────────────────────
@bp.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    return render_template("login.html")


@bp.post("/login")
def login_post():
    email    = request.form.get("email",    "").strip().lower()
    password = request.form.get("password", "")
    remember = bool(request.form.get("remember"))

    if not email or not password:
        flash("Email and password are required.", "error")
        return render_template("login.html", email=email)

    user = User.get_by_email(email)

    # Constant-time comparison protects against user enumeration
    if not user or not check_password_hash(user.password_hash, password):
        flash("Incorrect email or password.", "error")
        return render_template("login.html", email=email)

    login_user(user, remember=remember)
    flash(f"Welcome back, {user.full_name}!", "success")

    # Honour the "next" param Flask-Login sets on redirect
    next_page = request.args.get("next")
    if next_page and next_page.startswith("/"):
        return redirect(next_page)
    return redirect(url_for("main.index"))


# ── LOGOUT ────────────────────────────────────────────────────────────────────
@bp.get("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
