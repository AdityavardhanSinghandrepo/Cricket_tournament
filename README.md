# Cricket Tournament Manager

A full-stack web application built with **Python (Flask)**, **SQLite (SQLAlchemy)**, **Jinja2**, **Tailwind CSS**, and **vanilla JavaScript** to manage a 6-team cricket tournament—from team registration and squad management to live ball-by-ball scoring, public viewing, and automatic Points Table / Net Run Rate (NRR) standings.

---

## Features

### Admin Portal (`/admin`)
- **Session-Protected Access:** Secured via Flask signed session cookies (`secret_key`).
- **Team Management:** Create and delete up to 6 teams, with automatic syncing of `PointsTable` rows.
- **Global Controls:** Toggle team registration (`registration_open`) and live match status (`is_live`) via a persistent `Settings` table.
- **Squad Inspection:** View registered 11–13 player squads using safe HTML `data-*` attribute bindings.
- **Match Setup & Reset:** Select two teams to start a match (first selected bats first) or reset the entire tournament while preserving the default Admin account.

### Team Registration
- Teams log in using their assigned credentials to register **11–13 players**.

### Live Scoring & Public Scoreboard
- **Scorer Panel (`/A` — Admin Only):** Ball-by-ball event tracking (`0`–`6`, `WD`, `NB`, `W`), automatic strike rotation, end-of-over handling, bowler/batter stats tracking, and multi-step **Undo** powered by a LIFO snapshot stack (`copy.deepcopy`).
- **Public Live Scoreboard (`/B`):** Real-time spectator view updated via **short polling** (`GET /api/state` every 1.5 seconds with `{ cache: 'no-store' }`), displaying score, overs, CRR, recent balls, active batters, and side-by-side innings cards.

### Standings & Points Table (`/`)
- Automatically sorts teams by **Points** and **Net Run Rate (NRR)** computed from cumulative match totals (`runs_for`, `balls_for`, `runs_against`, `balls_against`).

---

## Tech Stack

- **Backend:** Python, Flask, Flask-SQLAlchemy
- **Database:** SQLite (`cricket.db`)
- **Templating:** Jinja2 (initial server-side rendering)
- **Frontend:** HTML, Tailwind CSS, Vanilla JavaScript (`fetch` API with `try...catch` and `response.ok` handling)

---

## Project Structure

```text
cricket_tournament/
├── app.py              # Flask routes, global match state, /api/ball, /api/undo, /api/state
├── models.py           # SQLAlchemy models (Admin, Team, Settings, PointsTable) & init_db()
├── cricket.db          # Auto-generated SQLite database (created on startup)
├── templates/
│   ├── index.html      # Home page, live status indicator & Points Table
│   ├── admin.html      # Admin dashboard for teams, registration & match controls
│   ├── A.html          # Admin-only ball-by-ball live scorer panel
│   └── B.html          # Public live scoreboard (auto-polled every 1.5s)
└── README.md
```

## Screenshots

### Home Page and Points Table
<img width="1014" height="596" alt="index_page" src="https://github.com/user-attachments/assets/366ab874-a0c9-48c1-a71d-65f7d387e6ca" />

### Admin Portal
<img width="1038" height="581" alt="Admin_page" src="https://github.com/user-attachments/assets/0cd6b487-dd4b-437f-9056-ec7065f7f6ea" />

### Live Scorer Panel (`/A`)
<img width="595" height="600" alt="scorer_page" src="https://github.com/user-attachments/assets/c5c8bb17-d29c-4824-b051-139d1b56d7fa" />

### Public Live Scoreboard (`/B`)
<img width="1045" height="599" alt="scoreboard_page" src="https://github.com/user-attachments/assets/8a4ceb84-1b80-497e-8045-d9ebcf3e919f" />





