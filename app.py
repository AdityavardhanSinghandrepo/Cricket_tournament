import copy
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from models import db, Admin, Team, Settings, PointsTable, init_db

app = Flask(__name__)
app.secret_key = 'change-this-secret-key-in-before-deploying'

# SQLite database configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///cricket.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Connect database to Flask app and create tables
init_db(app)

def get_settings():
    settings = Settings.query.first()
    if not settings:
        settings = Settings(registration_open=False, is_live=False)
        db.session.add(settings)
        db.session.commit()
    return settings

def get_or_create_points_row(team_name):
    row = PointsTable.query.filter_by(team_name=team_name).first()
    if not row:
        row = PointsTable(team_name=team_name)
        db.session.add(row)
    return row

def compute_nrr(row):
    for_rate = (row.runs_for / (row.balls_for / 6)) if row.balls_for > 0 else 0.0
    against_rate = (row.runs_against / (row.balls_against / 6)) if row.balls_against > 0 else 0.0
    return for_rate - against_rate

def get_standings():
    rows = PointsTable.query.all()
    standings = []
    for r in rows:
        nrr_val = compute_nrr(r)
        standings.append({
            'team_name': r.team_name,
            'played': r.played,
            'won': r.won,
            'lost': r.lost,
            'tied': r.tied,
            'points': r.points,
            'nrr_value': nrr_val,
            'nrr_display': f"{nrr_val:+.2f}"
        })
    standings.sort(key=lambda x: (x['points'], x['nrr_value']), reverse=True)
    return standings

# ---------------- LIVE MATCH STATE ----------------
def build_match_state(team_a_name, team_a_players, team_b_name, team_b_players):
    bat_list = [p for p in team_a_players if p] or [f"{team_a_name} P{i}" for i in range(1, 12)]
    bowl_list = [p for p in team_b_players if p] or [f"{team_b_name} P{i}" for i in range(1, 12)]
    return {
        "teams": {
            "teamA": {"name": team_a_name, "players": bat_list},
            "teamB": {"name": team_b_name, "players": bowl_list}
        },
        "batting_key": "teamA",
        "bowling_key": "teamB",
        "innings": 1,
        "target": None,
        "runs": 0,
        "wickets": 0,
        "legal_balls": 0,
        "striker": bat_list[0],
        "non_striker": bat_list[1] if len(bat_list) > 1 else bat_list[0],
        "bowler": bowl_list[0],
        "batter_stats": {},
        "bowler_stats": {},
        "current_over": [],
        "last_balls": [],
        "innings_history": [],
        "history": []
    }

state = build_match_state("Team A", [], "Team B", [])

def get_batter(name):
    if name not in state["batter_stats"]:
        state["batter_stats"][name] = {"runs": 0, "balls": 0, "fours": 0, "sixes": 0, "out": False}
    return state["batter_stats"][name]

def get_bowler(name):
    if name not in state["bowler_stats"]:
        state["bowler_stats"][name] = {"runs": 0, "balls": 0, "wickets": 0}
    return state["bowler_stats"][name]

def format_overs(balls):
    return f"{balls // 6}.{balls % 6}"

#Updatinf ball by ball events.
def public_state():
    data = {k: v for k, v in state.items() if k != "history"}
    data["overs_display"] = format_overs(state["legal_balls"])
    total_overs_float = state["legal_balls"] / 6
    data["crr"] = f"{(state['runs'] / total_overs_float):.2f}" if total_overs_float > 0 else "0.00"
    data["batting_name"] = state["teams"][state["batting_key"]]["name"]
    data["bowling_name"] = state["teams"][state["bowling_key"]]["name"]
    return data

# ---------------- TOURNAMENT & ADMIN ROUTES ----------------
@app.route('/')
def home():
    settings = get_settings()
    standings = get_standings()
    return render_template(
        'index.html',
        registration_open=settings.registration_open,
        is_live=settings.is_live,
        standings=standings
    )
#Verifying admin details, called from index.html page.
@app.route('/verify-admin', methods=['POST'])
def verify_admin():
    data = request.get_json()
    entered_password = data.get('password', '')

    admin = Admin.query.filter_by(username='Admin').first()
    if admin and admin.password == entered_password:
        session['is_admin'] = True
        return jsonify({'success': True, 'redirect': url_for('admin_page')})

    return jsonify({'success': False, 'message': 'Incorrect password'}), 401

@app.route('/admin')
def admin_page():
    if not session.get('is_admin'):
        return redirect(url_for('home'))
    teams = Team.query.order_by(Team.id.asc()).all()
    settings = get_settings()
    return render_template('admin.html', teams=teams, registration_open=settings.registration_open)

@app.route('/create-team', methods=['POST'])
def create_team():
    if not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    if Team.query.count() >= 6:
        return jsonify({'success': False, 'message': 'Cannot create more than 6 teams.'}), 400

    data = request.get_json()
    team_name = data.get('name', '').strip()
    team_password = data.get('password', '').strip()

    if not team_name or not team_password:
        return jsonify({'success': False, 'message': 'Team name and password are required.'}), 400
    if Team.query.filter_by(name=team_name).first():
        return jsonify({'success': False, 'message': 'A team with that name already exists.'}), 400

    new_team = Team(name=team_name, password=team_password)
    db.session.add(new_team)
    get_or_create_points_row(team_name)
    db.session.commit()

    all_teams = [{'id': t.id, 'name': t.name, 'password': t.password} for t in Team.query.order_by(Team.id.asc()).all()]
    settings = get_settings()
    return jsonify({'success': True, 'teams': all_teams, 'registration_open': settings.registration_open})

@app.route('/delete-team/<int:team_id>', methods=['DELETE'])
def delete_team(team_id):
    if not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    team = Team.query.get(team_id)
    if not team:
        return jsonify({'success': False, 'message': 'Team not found.'}), 404

    pts_row = PointsTable.query.filter_by(team_name=team.name).first()
    if pts_row:
        db.session.delete(pts_row)
    db.session.delete(team)
    db.session.commit()

    all_teams = [{'id': t.id, 'name': t.name, 'password': t.password} for t in Team.query.order_by(Team.id.asc()).all()]
    settings = get_settings()
    if len(all_teams) < 6 and settings.registration_open:
        settings.registration_open = False
        db.session.commit()

    return jsonify({'success': True, 'teams': all_teams, 'registration_open': settings.registration_open})

@app.route('/team-members/<int:team_id>', methods=['GET'])
def team_members(team_id):
    if not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    team = Team.query.get(team_id)
    if not team:
        return jsonify({'success': False, 'message': 'Team not found.'}), 404

    players = [getattr(team, f'player_{i}', '') or '' for i in range(1, 14)]
    return jsonify({'success': True, 'name': team.name, 'players': players})

@app.route('/toggle-registration', methods=['POST'])
def toggle_registration():
    if not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    settings = get_settings()
    team_count = Team.query.count()
    if not settings.registration_open and team_count < 6:
        return jsonify({'success': False, 'message': 'You need 6 teams before starting registration.'}), 400

    settings.registration_open = not settings.registration_open
    db.session.commit()
    return jsonify({'success': True, 'registration_open': settings.registration_open, 'team_count': team_count})

@app.route('/end-tournament', methods=['POST'])
def end_tournament():
    global state
    if not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    # Clear all tournament tables except Admin
    Team.query.delete()
    PointsTable.query.delete()

    settings = get_settings()
    settings.registration_open = False
    settings.is_live = False

    db.session.commit()

    # Reset in-memory live match state
    state = build_match_state("Team A", [], "Team B", [])
    return jsonify({'success': True, 'redirect': url_for('admin_page')})

@app.route('/team-login', methods=['GET', 'POST'])
def team_login():
    settings = get_settings()
    if not settings.registration_open:
        return redirect(url_for('home'))

    if request.method == 'POST':
        entered_password = request.form.get('password', '').strip()
        team = Team.query.filter_by(password=entered_password).first()
        if not team:
            return render_template('team_login.html', message='Invalid team password. Please try again.', status='error')
        session['team_id'] = team.id
        return redirect(url_for('team_register'))

    return render_template('team_login.html')

@app.route('/team-register', methods=['GET', 'POST'])
def team_register():
    settings = get_settings()
    if not settings.registration_open:
        return redirect(url_for('home'))

    team_id = session.get('team_id')
    if not team_id:
        return redirect(url_for('team_login'))

    team = Team.query.get(team_id)
    if not team:
        session.pop('team_id', None)
        return redirect(url_for('team_login'))

    if request.method == 'POST':
        players = []
        filled_count = 0
        for i in range(1, 14):
            name = request.form.get(f'player_{i}', '').strip()
            players.append(name)
            if name:
                filled_count += 1

        if filled_count < 11:
            return render_template(
                'team_register.html',
                team=team,
                players=players,
                error=f'Please enter at least 11 player names (you entered {filled_count}).'
            )

        for i in range(1, 14):
            setattr(team, f'player_{i}', players[i - 1])
        db.session.commit()

        session.pop('team_id', None)
        return render_template('team_register.html', team=team, players=players, success=True)

    players = [getattr(team, f'player_{i}', '') or '' for i in range(1, 14)]
    return render_template('team_register.html', team=team, players=players)

@app.route('/change-password', methods=['POST'])
def change_password():
    if not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    data = request.get_json()
    new_password = data.get('new_password', '').strip()
    if not new_password:
        return jsonify({'success': False, 'message': 'New password cannot be empty.'}), 400

    admin = Admin.query.filter_by(username='Admin').first()
    if admin:
        admin.password = new_password
        db.session.commit()
        session.pop('is_admin', None)
        return jsonify({'success': True, 'redirect': url_for('home')})

    return jsonify({'success': False, 'message': 'Admin account not found.'}), 404

#Admin logs out and session is cleared.
@app.route('/logout')
def logout():
    session.pop('is_admin', None)
    return redirect(url_for('home'))

# ---------------- CREATE MATCH & LIVE SCORING ROUTES ----------------
@app.route('/create-match')
def create_match_page():
    if not session.get('is_admin'):
        return redirect(url_for('home'))
    teams = Team.query.order_by(Team.id.asc()).all()
    if len(teams) < 6:
        return redirect(url_for('admin_page'))
    return render_template('create_match.html', teams=teams)

@app.route('/api/start-match', methods=['POST'])
def api_start_match():
    global state
    if not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    data = request.get_json()
    bat_id = data.get('batting_team_id')
    bowl_id = data.get('bowling_team_id')

    if not bat_id or not bowl_id or bat_id == bowl_id:
        return jsonify({'success': False, 'message': 'Please select 2 different teams.'}), 400

    bat_team = Team.query.get(bat_id)
    bowl_team = Team.query.get(bowl_id)
    if not bat_team or not bowl_team:
        return jsonify({'success': False, 'message': 'Selected teams not found.'}), 404

    bat_players = [getattr(bat_team, f'player_{i}', '') or '' for i in range(1, 14)]
    bowl_players = [getattr(bowl_team, f'player_{i}', '') or '' for i in range(1, 14)]

    state = build_match_state(bat_team.name, bat_players, bowl_team.name, bowl_players)

    settings = get_settings()
    settings.is_live = True
    db.session.commit()

    return jsonify({'success': True, 'redirect': url_for('page_a')})

@app.route('/A')
def page_a():
    if not session.get('is_admin'):
        return redirect(url_for('home'))
    return render_template('A.html')

@app.route('/B')
def page_b():
    return render_template('B.html')

@app.route('/api/state', methods=['GET'])
def api_state():
    return jsonify(public_state())

@app.route('/api/set_players', methods=['POST'])
def api_set_players():
    data = request.get_json()
    if "striker" in data:
        state["striker"] = data["striker"]
        get_batter(state["striker"])
    if "non_striker" in data:
        state["non_striker"] = data["non_striker"]
        get_batter(state["non_striker"])
    if "bowler" in data:
        state["bowler"] = data["bowler"]
        get_bowler(state["bowler"])
    return jsonify(public_state())

#Undo a ball.
@app.route('/api/ball', methods=['POST'])
def api_ball():
    data = request.get_json()
    event = data.get("event")
    extra_runs = int(data.get("extra_runs", 0))

    snapshot = {k: copy.deepcopy(v) for k, v in state.items() if k != "history"}
    state["history"].append(snapshot)

    bat = get_batter(state["striker"])
    bowl = get_bowler(state["bowler"])

    if event in ["0", "1", "2", "3", "4", "6"]:
        r = int(event)
        state["runs"] += r
        state["legal_balls"] += 1
        bat["runs"] += r
        bat["balls"] += 1
        if r == 4:
            bat["fours"] += 1
        elif r == 6:
            bat["sixes"] += 1
        bowl["runs"] += r
        bowl["balls"] += 1

        state["current_over"].append(event)
        state["last_balls"].append(event)

        if r % 2 == 1:
            state["striker"], state["non_striker"] = state["non_striker"], state["striker"]
        if state["legal_balls"] % 6 == 0:
            state["striker"], state["non_striker"] = state["non_striker"], state["striker"]
            state["current_over"] = []

    elif event == "WD":
        total_wd = 1 + extra_runs
        state["runs"] += total_wd
        bowl["runs"] += total_wd
        label = "WD" if extra_runs == 0 else f"WD+{extra_runs}"
        state["current_over"].append(label)
        state["last_balls"].append(label)
        if extra_runs % 2 == 1:
            state["striker"], state["non_striker"] = state["non_striker"], state["striker"]

    elif event == "NB":
        total_nb = 1 + extra_runs
        state["runs"] += total_nb
        bowl["runs"] += total_nb
        bat["runs"] += extra_runs
        bat["balls"] += 1
        label = "NB" if extra_runs == 0 else f"NB+{extra_runs}"
        state["current_over"].append(label)
        state["last_balls"].append(label)
        if extra_runs % 2 == 1:
            state["striker"], state["non_striker"] = state["non_striker"], state["striker"]

    elif event == "W":
        state["wickets"] += 1
        state["legal_balls"] += 1
        bat["balls"] += 1
        bat["out"] = True
        bowl["balls"] += 1
        bowl["wickets"] += 1
        state["current_over"].append("W")
        state["last_balls"].append("W")
        if state["legal_balls"] % 6 == 0:
            state["current_over"] = []

    state["last_balls"] = state["last_balls"][-12:]
    return jsonify(public_state())

@app.route('/api/swap_strike', methods=['POST'])
def api_swap_strike():
    state["striker"], state["non_striker"] = state["non_striker"], state["striker"]
    return jsonify(public_state())

@app.route('/api/undo', methods=['POST'])
def api_undo():
    if state["history"]:
        prev = state["history"].pop()
        prev["history"] = state["history"]
        state.clear()
        state.update(prev)
    return jsonify(public_state())

@app.route('/api/switch_innings', methods=['POST'])
def api_switch_innings():
    if state["innings"] == 1:
        state["innings_history"].append({
            "innings": 1,
            "batting_name": state["teams"][state["batting_key"]]["name"],
            "bowling_name": state["teams"][state["bowling_key"]]["name"],
            "runs": state["runs"],
            "wickets": state["wickets"],
            "legal_balls": state["legal_balls"],
            "overs_display": format_overs(state["legal_balls"]),
            "batter_stats": copy.deepcopy(state["batter_stats"]),
            "bowler_stats": copy.deepcopy(state["bowler_stats"])
        })

    state["target"] = state["runs"] + 1
    state["innings"] = 2
    state["batting_key"], state["bowling_key"] = state["bowling_key"], state["batting_key"]
    state["runs"] = 0
    state["wickets"] = 0
    state["legal_balls"] = 0
    state["batter_stats"] = {}
    state["bowler_stats"] = {}
    state["current_over"] = []
    state["last_balls"] = []
    state["history"] = []
    bat_players = state["teams"][state["batting_key"]]["players"]
    bowl_players = state["teams"][state["bowling_key"]]["players"]
    state["striker"] = bat_players[0]
    state["non_striker"] = bat_players[1] if len(bat_players) > 1 else bat_players[0]
    state["bowler"] = bowl_players[0]
    return jsonify(public_state())

@app.route('/api/finish_match', methods=['POST'])
def api_finish_match():
    if not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    team_a_name = state["teams"]["teamA"]["name"]
    team_b_name = state["teams"]["teamB"]["name"]

    runs = {team_a_name: 0, team_b_name: 0}
    balls = {team_a_name: 0, team_b_name: 0}

    for inn in state["innings_history"]:
        b_name = inn["batting_name"]
        if b_name in runs:
            runs[b_name] += inn["runs"]
            balls[b_name] += inn.get("legal_balls", 0)

    current_bat = state["teams"][state["batting_key"]]["name"]
    if current_bat in runs:
        runs[current_bat] += state["runs"]
        balls[current_bat] += state["legal_balls"]

    row_a = get_or_create_points_row(team_a_name)
    row_b = get_or_create_points_row(team_b_name)

    row_a.played += 1
    row_b.played += 1

    row_a.runs_for += runs[team_a_name]
    row_a.balls_for += balls[team_a_name]
    row_a.runs_against += runs[team_b_name]
    row_a.balls_against += balls[team_b_name]

    row_b.runs_for += runs[team_b_name]
    row_b.balls_for += balls[team_b_name]
    row_b.runs_against += runs[team_a_name]
    row_b.balls_against += balls[team_a_name]

    if runs[team_a_name] > runs[team_b_name]:
        row_a.won += 1
        row_a.points += 2
        row_b.lost += 1
    elif runs[team_b_name] > runs[team_a_name]:
        row_b.won += 1
        row_b.points += 2
        row_a.lost += 1
    else:
        row_a.tied += 1
        row_b.tied += 1
        row_a.points += 1
        row_b.points += 1

    settings = get_settings()
    settings.is_live = False
    db.session.commit()
    return jsonify({'success': True, 'redirect': url_for('home')})

@app.route('/api/reset', methods=['POST'])
def api_reset():
    global state
    t_a = state["teams"]["teamA"]
    t_b = state["teams"]["teamB"]
    state = build_match_state(t_a["name"], t_a["players"], t_b["name"], t_b["players"])
    return jsonify(public_state())

if __name__ == '__main__':
    # app.run(host='0.0.0.0', port=5000, debug=True)
    app.run(debug=True)