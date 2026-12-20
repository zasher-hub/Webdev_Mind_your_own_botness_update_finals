# Mind Your Botness (Finals: FastAPI version)

> Ryan Gosling respects your privacy. AI should too.

A privacy-focused social media app. The midterm was a frontend-only prototype; this finals version adds a **FastAPI backend** with a **SQLite database**, **authentication (JWT)** and **authorization (roles + ownership)**.

## Tech stack
HTML, CSS, vanilla JavaScript (frontend) · Python, FastAPI, SQLite, bcrypt, PyJWT (backend)

## How to run
```bash
pip install -r backend/requirements.txt
cd backend
python -m uvicorn main:app --reload
```
Open **http://127.0.0.1:8000** (the website) or **http://127.0.0.1:8000/docs** (interactive API documentation).
The database file `backend/botness.db` is created automatically on first run.

## Project structure
```
mind-your-botness/
├── backend/
│   ├── main.py            API, database, authentication and authorization
│   └── requirements.txt
├── frontend/
│   ├── index.html         Login
│   ├── signup.html        Create account
│   ├── feed.html          Posts (create, like, delete)
│   ├── profile.html       Profile, edit bio, delete account, admin panel
│   ├── about.html
│   ├── privacy.html
│   ├── Styles.css
│   ├── script.js
│   └── 157012_v9_bd.jpg
└── README.md
```

## Authentication (who are you?)
- Passwords are hashed with **bcrypt**; the real password is never stored.
- `/api/signup` and `/api/login` return a **JWT** that expires after 2 hours.
- Every other route requires the header `Authorization: Bearer <token>`. A missing, fake or expired token gets **401 Unauthorized**.
- The website keeps the token in `sessionStorage`, so closing the tab logs you out.

## Authorization (what are you allowed to do?)
| Role | Can do |
|---|---|
| `user` | Read the feed, post, like, edit own bio, delete **only their own** posts, delete own account |
| `admin` | Everything a user can, plus delete **any** post, list users, and delete users |

- The **first account created** becomes the admin.
- A user trying to delete someone else's post or open an admin route gets **403 Forbidden**.

## API routes
| Method | Route | Access | Description |
|---|---|---|---|
| POST | `/api/signup` | Public | Create account, returns token |
| POST | `/api/login` | Public | Log in, returns token |
| GET | `/api/me` | Logged in | View my profile |
| PUT | `/api/me` | Logged in | Update my bio |
| DELETE | `/api/me` | Logged in | Delete my account and posts |
| GET | `/api/posts` | Logged in | List all posts |
| POST | `/api/posts` | Logged in | Create a post (max 280 chars) |
| DELETE | `/api/posts/{id}` | Owner or admin | Delete a post |
| POST | `/api/posts/{id}/like` | Logged in | Like / unlike a post |
| GET | `/api/admin/users` | Admin | List all users |
| DELETE | `/api/admin/users/{id}` | Admin | Delete a user |

Status codes used: `200/201` success · `401` not logged in · `403` not allowed · `404` not found · `409` username taken · `422` invalid input.

## Database tables
- **users**: id, username, email, password_hash, bio, role, created
- **posts**: id, user_id, content, created
- **likes**: user_id, post_id

## Security notes
- Input validated with Pydantic (username format, email, lengths).
- Posts are rendered with `textContent`, so pasted `<script>` tags cannot run (XSS-safe).
- SQL uses parameterized queries (no SQL injection).
- The JWT secret is generated on first run and stored in `backend/.secret` (or set the `SECRET_KEY` environment variable).

## Quick test
1. Sign up the first account (becomes admin) and create a post.
2. Log out, sign up a second account. It can like the post but has no Delete button on it.
3. Try `DELETE /api/posts/1` as the second user in `/docs`. It returns **403**.
