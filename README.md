# Task 4.3 — Pomodoro, Habits & Tasks Dashboard

This repository contains a **Flask-based productivity dashboard** that combines three key features:  
- ⏳ **Pomodoro Timer** — Track focus and break sessions.  
- ✅ **Habits Tracker** — Build streaks by marking daily habits.  
- 📝 **To-Do List** — Add, complete, and manage personal tasks.  

The app was containerized and deployed with Docker to demonstrate how a more complex web application can be packaged and shared consistently across environments.

---

## 📂 Code Overview
- **app.py**  
  The main Flask application, which defines the database setup (SQLite) and serves a single-page HTML dashboard.  
  - Routes (`/api/session`, `/api/stats`, `/api/habits`, `/api/tasks`) handle backend logic for Pomodoro sessions, habit streaks, and tasks.  
  - An inline HTML+CSS+JS template provides the full interactive frontend.  

- **Dockerfile**  
  Instructions for building a Docker image that runs the Flask app inside a container.  

- **requirements.txt**  
  Lists the dependencies required (`Flask`, `sqlite3`, etc.).

---

## ▶️ Running the App Locally (without Docker)

1. **Clone the Repository**:
   ```bash
   git clone https://github.com/Eshitamjn20/SWE40006_Task4.3.git
   cd SWE40006_Task4.3

2. ** Set up a Python environment **
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```
3. ** Install requirements **
   ```bash
   pip install -r requirements.txt
   ```     
4. ** Run the app **
   ```bash
   python app.py
   ```
5. Visit http://localhost:4000 in your browser to see it running

## 🐳Running with Docker

   ```bash
docker login
docker build -t eshita20/pomo:1.1 .
docker push eshita20/pomo:1.1
docker run -d -p 4000:80 eshita20/pomo:1.1


   ```
## 👩‍💻 Author  

**Eshita Mahajan (104748964)**  
SWE40006 – Software Deployment and Evolution (Semester II, 2025)  

   


   
   
