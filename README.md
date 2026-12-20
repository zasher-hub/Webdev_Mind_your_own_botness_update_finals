# Mind Your Botness (Finals Version)

> Ryan Gosling respects your privacy. AI should too.

This is our social media website project focused on privacy. For our midterm, we only made the frontend. For finals, we added a backend using FastAPI and SQLite to make the website functional.

## Technologies Used
- Frontend: HTML, CSS, JavaScript
- Backend: Python, FastAPI
- Database: SQLite

## Features
- Sign up and log in
- Create, like, and delete posts
- Edit profile bio
- Delete account
- User and admin roles
- Password protection and authentication
- Admin can manage users and posts

## How to Run

Open the project folder in VS Code and run:

1. Install the requirements:
   pip install -r backend/requirements.txt

2. Go to the backend folder:
   cd backend

3. Start the server:
   python -m uvicorn main:app --reload

4. Open http://127.0.0.1:8000 in your browser.

## Project Structure
- backend/ - Contains the API, database, and authentication.
- frontend/ - Contains the website pages, CSS, and JavaScript.

## About the Project
The goal of this project is to create a simple social media website where users can interact while keeping their accounts and information protected.
