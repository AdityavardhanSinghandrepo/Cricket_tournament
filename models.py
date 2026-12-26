from flask_sqlalchemy import SQLAlchemy

# Initialize SQLAlchemy without attaching it to an app yet
db = SQLAlchemy()

# Admin Table Model
class Admin(db.Model):
    __tablename__ = 'admin'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)

# Team Table Model (name, password, + 13 empty player columns)
class Team(db.Model):
    __tablename__ = 'teams'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    player_1 = db.Column(db.String(100), nullable=True, default='')
    player_2 = db.Column(db.String(100), nullable=True, default='')
    player_3 = db.Column(db.String(100), nullable=True, default='')
    player_4 = db.Column(db.String(100), nullable=True, default='')
    player_5 = db.Column(db.String(100), nullable=True, default='')
    player_6 = db.Column(db.String(100), nullable=True, default='')
    player_7 = db.Column(db.String(100), nullable=True, default='')
    player_8 = db.Column(db.String(100), nullable=True, default='')
    player_9 = db.Column(db.String(100), nullable=True, default='')
    player_10 = db.Column(db.String(100), nullable=True, default='')
    player_11 = db.Column(db.String(100), nullable=True, default='')
    player_12 = db.Column(db.String(100), nullable=True, default='')
    player_13 = db.Column(db.String(100), nullable=True, default='')

# Tournament Settings Table Model
class Settings(db.Model):
    __tablename__ = 'settings'
    id = db.Column(db.Integer, primary_key=True)
    registration_open = db.Column(db.Boolean, default=False, nullable=False)
    is_live = db.Column(db.Boolean, default=False, nullable=False)

# Points Table Model
class PointsTable(db.Model):
    __tablename__ = 'points_table'
    id = db.Column(db.Integer, primary_key=True)
    team_name = db.Column(db.String(100), unique=True, nullable=False)
    played = db.Column(db.Integer, default=0, nullable=False)
    won = db.Column(db.Integer, default=0, nullable=False)
    lost = db.Column(db.Integer, default=0, nullable=False)
    tied = db.Column(db.Integer, default=0, nullable=False)
    points = db.Column(db.Integer, default=0, nullable=False)
    runs_for = db.Column(db.Integer, default=0, nullable=False)
    balls_for = db.Column(db.Integer, default=0, nullable=False)
    runs_against = db.Column(db.Integer, default=0, nullable=False)
    balls_against = db.Column(db.Integer, default=0, nullable=False)

# Helper function to create tables and seed default records
def init_db(app):
    db.init_app(app)
    with app.app_context():
        db.create_all()
        if not Admin.query.filter_by(username='Admin').first():
            default_admin = Admin(username='Admin', password='1234567890')
            db.session.add(default_admin)
        if not Settings.query.first():
            default_settings = Settings(registration_open=False, is_live=False)
            db.session.add(default_settings)
        # Ensure all existing teams have a row in points_table
        for team in Team.query.all():
            if not PointsTable.query.filter_by(team_name=team.name).first():
                db.session.add(PointsTable(team_name=team.name))
        db.session.commit()
