import os
import re
import secrets
from datetime import date, datetime, time, timedelta
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import URL, func
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

db = SQLAlchemy()

ROLES = {"student", "assistant", "admin"}
EMAIL_DOMAINS = {
    "student": {"student.uet.pk"},
    "assistant": {"uet.pk"},
    "admin": {"uet.pk"},
}
DEPARTMENTS = {
    "Computer Science", "Software Engineering", "Electrical Engineering",
    "Mechanical Engineering", "Civil Engineering", "Biomedical Engineering",
    "Mathematics", "Physics",
}
GRACE_MINUTES = 15
RESOURCES = [
    ("PC1", "Computer Science", "Computer Science Lab 2.02", "Desktop computer for programming, coursework and software labs."),
    ("PC2", "Computer Science", "Computer Science Lab 2.02", "Desktop computer for programming, coursework and software labs."),
    ("PC3", "Computer Science", "Computer Science Lab 2.02", "Desktop computer for programming, coursework and software labs."),
    ("PC1", "Computer Science", "Computer Science Lab 2.03", "Desktop computer for programming, coursework and software labs."),
    ("PC2", "Computer Science", "Computer Science Lab 2.03", "Desktop computer for programming, coursework and software labs."),
    ("PC3", "Computer Science", "Computer Science Lab 2.03", "Desktop computer for programming, coursework and software labs."),
    ("Projector", "Computer Science", "Computer Science Lab 2.03", "Projector for presentations, demonstrations and group sessions."),
]
SEED_ITEMS = [
    ("Lab attendance register", "Green hardcover register with 'Lab Attendance' on the cover and a pen clipped inside.", "Documents", "Found", "Computer Science Lab 2.03", date(2026, 10, 20), "Unclaimed"),
    ("USB flash drive", "Black SanDisk 32 GB drive with a green keychain, found plugged into a PC.", "Electronics", "Found", "Computer Science Lab 2.02", date(2026, 10, 21), "Unclaimed"),
    ("Wired keyboard", "Black Logitech keyboard with a missing Q key cap, left on a desk.", "Electronics", "Found", "Library", date(2026, 10, 18), "Resolved"),
    ("Navy blue backpack", "Backpack with a laptop sleeve and a water bottle in the side pocket.", "Personal", "Found", "Cafeteria", date(2026, 10, 24), "Unclaimed"),
]


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(180), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    roll_no = db.Column(db.String(20))
    roll_no_key = db.Column(db.String(20), unique=True)
    department = db.Column(db.String(80))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)


class Resource(db.Model):
    __tablename__ = "resources"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    department = db.Column(db.String(80), nullable=False)
    lab = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255), nullable=False)
    maintenance = db.Column(db.Boolean, nullable=False, default=False)


class Booking(db.Model):
    __tablename__ = "bookings"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    resource_id = db.Column(db.Integer, db.ForeignKey("resources.id"), nullable=False)
    start_at = db.Column(db.DateTime, nullable=False)
    end_at = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Reserved")
    verified_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    user = db.relationship("User")
    resource = db.relationship("Resource")
    __table_args__ = (db.Index("idx_booking_resource_time", "resource_id", "start_at", "end_at"),)


class LostItem(db.Model):
    __tablename__ = "lost_items"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    kind = db.Column(db.String(10), nullable=False)
    location = db.Column(db.String(160), nullable=False)
    reported_on = db.Column(db.Date, nullable=False, default=date.today)
    status = db.Column(db.String(20), nullable=False, default="Unclaimed")
    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id"))


class Claim(db.Model):
    __tablename__ = "claims"
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("lost_items.id"), nullable=False)
    claimant_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    proof = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Pending")
    decided_at = db.Column(db.DateTime)
    item = db.relationship("LostItem")
    claimant = db.relationship("User")


def create_app(test_config=None):
    app = Flask(__name__)
    production = os.getenv("APP_ENV", "development").lower() == "production"
    secret_key = os.getenv("SECRET_KEY")
    if production and (
        not secret_key or len(secret_key) < 32 or secret_key.startswith("replace-with-")
    ):
        raise RuntimeError("Set a unique SECRET_KEY of at least 32 characters in production.")
    if production:
        bootstrap_passwords = (
            os.getenv("BOOTSTRAP_ADMIN_PASSWORD", ""),
            os.getenv("BOOTSTRAP_ASSISTANT_PASSWORD", ""),
        )
        if (
            any(len(password) < 12 for password in bootstrap_passwords)
            or bootstrap_passwords[0] == bootstrap_passwords[1]
        ):
            raise RuntimeError(
                "Production requires distinct bootstrap passwords of at least 12 characters."
            )
    secure_cookie_setting = os.getenv("SESSION_COOKIE_SECURE")
    secure_cookie = production or (secure_cookie_setting or "").lower() == "true"
    database_url = os.getenv("DATABASE_URL") or URL.create(
        "mysql+pymysql",
        username=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        database=os.getenv("DB_NAME", "campuspulse"),
    )
    app.config.update(
        SECRET_KEY=secret_key or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "pool_recycle": 1800},
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=secure_cookie,
        MAX_CONTENT_LENGTH=1024 * 1024,
    )
    if test_config:
        app.config.update(test_config)
    db.init_app(app)

    def json_error(message, status, fields=None):
        body = {"error": message}
        if fields:
            body["fields"] = fields
        return jsonify(body), status

    def get_current_user():
        user_id = session.get("user_id")
        return db.session.get(User, user_id) if user_id else None

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = get_current_user()
            if not user:
                return json_error("Please sign in.", 401)
            return view(*args, **kwargs)
        return wrapped

    def roles_required(*roles):
        def decorator(view):
            @wraps(view)
            def wrapped(*args, **kwargs):
                user = get_current_user()
                if not user:
                    return json_error("Please sign in.", 401)
                if user.role not in roles:
                    return json_error("You do not have permission to do that.", 403)
                return view(*args, **kwargs)
            return wrapped
        return decorator

    def request_data():
        return request.get_json(silent=True) or {}

    def validate_profile(name, email, role, roll_no=None, department=None, include_student_fields=False):
        errors = {}
        if len(name) < 2 or len(name) > 80:
            errors["name"] = "Enter your full name (2 to 80 characters)."
        if len(email) > 180 or not re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)*\.[A-Za-z]{2,}", email):
            errors["email"] = "Enter a valid email address."
        elif email.rsplit("@", 1)[1].lower() not in EMAIL_DOMAINS[role]:
            permitted = " or ".join("@" + value for value in sorted(EMAIL_DOMAINS[role]))
            errors["email"] = "This email domain is not permitted for this account. Use " + permitted + "."
        if role == "student" and include_student_fields:
            roll_no = (roll_no or "").strip()
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9\-/]{2,19}", roll_no) or not re.search(r"\d", roll_no):
                errors["rollNo"] = "Enter a valid roll number such as CS-810 (letters, digits and hyphens; must contain a digit)."
            if department not in DEPARTMENTS:
                errors["department"] = "Select your department."
        return errors

    def public_user(user):
        return {
            "id": user.id, "name": user.name, "email": user.email,
            "role": user.role, "createdAt": user.created_at.isoformat(),
            "rollNo": user.roll_no, "department": user.department,
        }

    def update_booking_states():
        now = datetime.now()
        rows = Booking.query.filter(
            Booking.status.in_(("Reserved", "Confirmed"))
        ).all()
        changed = False
        for booking in rows:
            if booking.status == "Confirmed" and booking.end_at <= now:
                booking.status = "Completed"
                changed = True
            elif booking.status == "Reserved" and min(
                booking.start_at + timedelta(minutes=GRACE_MINUTES), booking.end_at
            ) < now:
                booking.status = "Unverified"
                changed = True
        if changed:
            db.session.commit()
        return changed

    def resource_status(resource, now=None):
        now = now or datetime.now()
        if resource.maintenance:
            return "Under Maintenance"
        rows = Booking.query.filter(
            Booking.resource_id == resource.id,
            Booking.status.in_(("Reserved", "Confirmed")),
        ).all()
        if any(row.status == "Confirmed" and row.start_at <= now < row.end_at for row in rows):
            return "In use"
        return "Booked" if rows else "Available"

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.get("/api/health")
    def health():
        try:
            db.session.execute(db.text("SELECT 1"))
        except Exception:
            db.session.rollback()
            return jsonify({"status": "error", "database": "unavailable"}), 503
        return jsonify({"status": "ok", "database": "connected"})

    @app.post("/api/register")
    def register():
        data = request_data()
        name = str(data.get("name", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        role = data.get("role")
        password = data.get("password", "")
        if role not in ("student", "assistant"):
            return json_error("Administrators cannot self-register.", 400, {"role": "Choose Student or Lab Assistant."})
        errors = validate_profile(name, email, role, data.get("rollNo"), data.get("department"), role == "student")
        if not isinstance(password, str) or not 8 <= len(password) <= 128:
            errors["password"] = "Use a password of 8 to 128 characters."
        if errors:
            return json_error("Please correct the highlighted fields.", 400, errors)
        if User.query.filter(func.lower(User.email) == email).first():
            return json_error("An account with this email already exists.", 409, {"email": "Already registered."})
        roll_no = str(data.get("rollNo", "")).strip() if role == "student" else None
        roll_key = roll_no.upper() if roll_no else None
        if roll_key and User.query.filter_by(roll_no_key=roll_key).first():
            return json_error("This roll number is already registered.", 409, {"rollNo": "Already registered."})
        user = User(
            name=name, email=email, role=role,
            password_hash=generate_password_hash(password),
            roll_no=roll_no, roll_no_key=roll_key,
            department=data.get("department") if role == "student" else None,
        )
        db.session.add(user)
        db.session.commit()
        return jsonify({"message": "Account created. You can now sign in."}), 201

    @app.post("/api/login")
    def login():
        data = request_data()
        email = str(data.get("email", "")).strip().lower()
        password = data.get("password", "")
        role = data.get("role")
        if role not in ROLES:
            return json_error("Select the role you registered with.", 400, {"role": "Select a role."})
        if not isinstance(password, str):
            password = ""
        user = User.query.filter(func.lower(User.email) == email).first()
        if not user or not check_password_hash(user.password_hash, password):
            return json_error("Invalid email or password.", 401)
        if user.role != role:
            return json_error(
                "This account is not registered as " + {"student": "a Student", "assistant": "a Lab Assistant", "admin": "an Administrator"}[role] + ". Select the role you registered with.",
                403, {"role": "Does not match your account."},
            )
        if user.role == "student":
            entered = str(data.get("rollNo", "")).strip()
            if user.roll_no and entered and entered.upper() != user.roll_no_key:
                return json_error("The roll number does not match this account.", 403, {"rollNo": "Does not match your account."})
            if not user.roll_no:
                errors = validate_profile(user.name, user.email, user.role, entered, user.department, True)
                if "rollNo" in errors:
                    return json_error("Your account has no roll number saved yet. Enter your roll number to continue.", 400, {"rollNo": errors["rollNo"]})
                roll_key = entered.upper()
                if User.query.filter_by(roll_no_key=roll_key).first():
                    return json_error("This roll number is already registered to another account.", 409, {"rollNo": "Already registered."})
                user.roll_no, user.roll_no_key = entered, roll_key
                db.session.commit()
        session.clear()
        session["user_id"] = user.id
        session["role"] = user.role
        session.permanent = True
        return jsonify({"user": public_user(user)})

    @app.get("/api/me")
    @login_required
    def me():
        return jsonify({"user": public_user(get_current_user())})

    @app.put("/api/me")
    @login_required
    def update_me():
        user = get_current_user()
        data = request_data()
        name = str(data.get("name", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        errors = validate_profile(name, email, user.role)
        if errors:
            return json_error("Please correct the highlighted fields.", 400, errors)
        if User.query.filter(func.lower(User.email) == email, User.id != user.id).first():
            return json_error("Another account already uses that email.", 409, {"email": "Already in use."})
        user.name, user.email = name, email
        db.session.commit()
        return jsonify({"user": public_user(user)})

    @app.post("/api/logout")
    @login_required
    def logout():
        session.clear()
        return jsonify({"message": "Signed out."})

    @app.get("/api/users")
    @roles_required("admin")
    def users():
        return jsonify({"users": [public_user(user) for user in User.query.order_by(User.name).all()]})

    @app.get("/api/directory")
    @roles_required("assistant", "admin")
    def directory():
        return jsonify({"users": [public_user(user) for user in User.query.order_by(User.name).all()]})

    @app.get("/api/state")
    @login_required
    def state():
        update_booking_states()
        user = get_current_user()
        resources = Resource.query.order_by(Resource.id).all()
        booking_query = Booking.query
        claim_query = Claim.query
        if user.role == "student":
            booking_query = booking_query.filter_by(user_id=user.id)
            claim_query = claim_query.filter_by(claimant_id=user.id)
        bookings = booking_query.order_by(Booking.start_at).all()
        items = LostItem.query.order_by(LostItem.reported_on.desc(), LostItem.id.desc()).all()
        claims = claim_query.order_by(Claim.id.desc()).all()
        return jsonify({
            "resources": [{
                "id": resource.id, "name": resource.name, "dept": resource.department,
                "lab": resource.lab, "desc": resource.description,
                "maintenance": resource.maintenance, "status": resource_status(resource),
            } for resource in resources],
            "bookings": [{
                "id": booking.id, "res": booking.resource_id, "userId": booking.user_id,
                "snap": {"name": booking.user.name, "email": booking.user.email,
                         "rollNo": booking.user.roll_no, "department": booking.user.department},
                "date": booking.start_at.date().isoformat(),
                "start": booking.start_at.strftime("%H:%M"), "end": booking.end_at.strftime("%H:%M"),
                "status": booking.status, "verified": booking.verified_at is not None,
                "verifiedAt": booking.verified_at.isoformat() if booking.verified_at else None,
                "createdAt": booking.created_at.isoformat(),
            } for booking in bookings],
            "items": [{
                "id": item.id, "title": item.title, "desc": item.description,
                "cat": item.category, "kind": item.kind, "found_at": item.location,
                "date": item.reported_on.isoformat(), "status": item.status,
                "reportedBy": item.reporter_id,
            } for item in items],
            "claims": [{
                "id": claim.id, "item": claim.item_id, "userId": claim.claimant_id,
                "snap": {"name": claim.claimant.name, "rollNo": claim.claimant.roll_no,
                         "department": claim.claimant.department},
                "proof": claim.proof, "status": claim.status,
            } for claim in claims],
        })

    @app.post("/api/sweep")
    @login_required
    def sweep():
        return jsonify({"changed": update_booking_states()})

    @app.post("/api/bookings")
    @roles_required("student")
    def create_booking():
        data = request_data()
        try:
            resource_id = int(data["res"])
            booking_date = datetime.strptime(data["date"], "%Y-%m-%d").date()
            start_at = datetime.combine(booking_date, datetime.strptime(data["start"], "%H:%M").time())
            end_at = datetime.combine(booking_date, datetime.strptime(data["end"], "%H:%M").time())
        except (KeyError, TypeError, ValueError):
            return json_error("Choose a valid date and time.", 400, {"date": "Choose a valid date and time."})
        now = datetime.now()
        if start_at >= end_at:
            return json_error("End time must be after start time.", 400, {"end": "End time must be after start time."})
        if start_at < now.replace(second=0, microsecond=0):
            return json_error("The start time has already passed. Choose a later time.", 400, {"start": "The start time has already passed."})
        if start_at > now + timedelta(days=365):
            return json_error("Bookings can be made up to one year ahead.", 400, {"date": "Bookings can be made up to one year ahead."})
        update_booking_states()
        resource = Resource.query.filter_by(id=resource_id).with_for_update().first()
        if not resource:
            return json_error("Resource not found.", 404, {"res": "Resource not found."})
        if resource.maintenance:
            return json_error(resource.name + " is under maintenance and cannot be booked.", 409, {"res": "Under maintenance."})
        conflict = Booking.query.filter(
            Booking.resource_id == resource_id,
            Booking.status.in_(("Reserved", "Confirmed")),
            Booking.start_at < end_at,
            Booking.end_at > start_at,
        ).first()
        if conflict:
            return json_error(
                resource.name + " is already booked " + conflict.start_at.strftime("%H:%M") + "–" +
                conflict.end_at.strftime("%H:%M") + " on " + conflict.start_at.date().isoformat() +
                ". Choose another time.",
                409, {"start": "This slot is already booked."},
            )
        booking = Booking(
            user_id=get_current_user().id, resource_id=resource_id,
            start_at=start_at, end_at=end_at, status="Reserved",
        )
        db.session.add(booking)
        db.session.commit()
        return jsonify({"id": booking.id, "status": booking.status}), 201

    @app.post("/api/bookings/<int:booking_id>/cancel")
    @roles_required("student")
    def cancel_booking(booking_id):
        update_booking_states()
        booking = db.session.get(Booking, booking_id)
        if not booking:
            return json_error("Booking not found.", 404)
        if booking.user_id != get_current_user().id:
            return json_error("You can only cancel your own bookings.", 403)
        if booking.status not in ("Reserved", "Confirmed"):
            return json_error("This booking is " + booking.status + " and can no longer be cancelled.", 409)
        booking.status = "Cancelled"
        db.session.commit()
        return jsonify({"ok": True})

    @app.post("/api/bookings/<int:booking_id>/verify")
    @roles_required("assistant")
    def verify_booking(booking_id):
        update_booking_states()
        booking = db.session.get(Booking, booking_id)
        if not booking:
            return json_error("Booking not found.", 404)
        if booking.status != "Reserved":
            return json_error("Only Reserved bookings can be verified. This one is " + booking.status + ".", 409)
        booking.status = "Confirmed"
        booking.verified_at = datetime.now()
        db.session.commit()
        return jsonify({"ok": True})

    @app.put("/api/resources/<int:resource_id>/maintenance")
    @roles_required("admin")
    def maintenance(resource_id):
        resource = Resource.query.filter_by(id=resource_id).with_for_update().first()
        if not resource:
            return json_error("Resource not found.", 404)
        data = request_data()
        if not isinstance(data.get("maintenance"), bool):
            return json_error("Maintenance must be true or false.", 400)
        resource.maintenance = data["maintenance"]
        db.session.commit()
        active = Booking.query.filter(
            Booking.resource_id == resource.id,
            Booking.status.in_(("Reserved", "Confirmed")),
        ).count()
        return jsonify({"ok": True, "activeBookings": active})

    @app.post("/api/items")
    @roles_required("student")
    def create_item():
        data = request_data()
        title = str(data.get("title", "")).strip()
        description = str(data.get("desc", "")).strip()
        location = re.sub(r"\s+", " ", str(data.get("found_at", "")).strip())
        kind = data.get("kind")
        category = str(data.get("cat", "Other")).strip()
        if not title or len(title) > 120 or len(description) < 10 or len(location) < 2:
            return json_error("Enter an item name, location and description (10+ characters).", 400)
        if kind not in ("Lost", "Found"):
            return json_error("Choose Lost or Found.", 400, {"kind": "Choose Lost or Found."})
        item = LostItem(
            title=title, description=description, category=category[:50], kind=kind,
            location=location[:160], reported_on=date.today(), reporter_id=get_current_user().id,
        )
        db.session.add(item)
        db.session.commit()
        return jsonify({"id": item.id, "ok": True}), 201

    @app.post("/api/items/<int:item_id>/claims")
    @roles_required("student")
    def create_claim(item_id):
        data = request_data()
        proof = str(data.get("proof", "")).strip()
        if len(proof) < 15:
            return json_error("A proof description is required (15+ characters).", 400, {"proof": "A proof description is required (15+ characters)."})
        item = db.session.get(LostItem, item_id)
        if not item:
            return json_error("Item not found.", 404)
        if item.status == "Resolved":
            return json_error("This item is Resolved and cannot be claimed.", 409)
        user_id = get_current_user().id
        duplicate = Claim.query.filter_by(item_id=item_id, claimant_id=user_id, status="Pending").first()
        if duplicate:
            return json_error("You already have a pending claim for this item.", 409)
        claim = Claim(item_id=item_id, claimant_id=user_id, proof=proof)
        item.status = "Claim_Pending"
        db.session.add(claim)
        db.session.commit()
        return jsonify({"id": claim.id, "ok": True}), 201

    @app.post("/api/claims/<int:claim_id>/decision")
    @roles_required("admin")
    def decide_claim(claim_id):
        data = request_data()
        decision = data.get("decision")
        if decision not in ("Approved", "Rejected"):
            return json_error("Choose Approved or Rejected.", 400)
        claim = db.session.get(Claim, claim_id)
        if not claim:
            return json_error("Claim not found.", 404)
        if claim.status != "Pending":
            return json_error("This claim has already been decided.", 409)
        if decision == "Approved" and claim.item.status == "Resolved":
            return json_error("This item is already Resolved.", 409)
        claim.status = decision
        claim.decided_at = datetime.now()
        if decision == "Approved":
            claim.item.status = "Resolved"
            other_pending = Claim.query.filter(
                Claim.item_id == claim.item_id, Claim.status == "Pending", Claim.id != claim.id
            ).all()
            for other in other_pending:
                other.status = "Rejected"
                other.decided_at = datetime.now()
        else:
            pending = Claim.query.filter_by(item_id=claim.item_id, status="Pending").count()
            claim.item.status = "Claim_Pending" if pending else "Unclaimed"
        db.session.commit()
        return jsonify({"ok": True, "status": claim.status})

    @app.get("/")
    def frontend():
        return serve_frontend("index.html")

    @app.get("/<path:path>")
    def frontend_assets(path):
        if path.startswith("api/"):
            return json_error("Not found.", 404)
        return serve_frontend(path)

    def serve_frontend(path):
        frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "FRONTEND"))
        return send_from_directory(frontend_dir, path)

    return app


app = create_app()


def seed_database():
    if Resource.query.count() == 0:
        db.session.add_all([
            Resource(name=name, department=department, lab=lab, description=description)
            for name, department, lab, description in RESOURCES
        ])
    if LostItem.query.count() == 0:
        db.session.add_all([
            LostItem(title=title, description=description, category=category, kind=kind,
                     location=location, reported_on=reported_on, status=status)
            for title, description, category, kind, location, reported_on, status in SEED_ITEMS
        ])
    legacy_password = os.getenv("BOOTSTRAP_STAFF_PASSWORD")
    for name, email, role, password in (
        ("Ihtisham", "ihtisham@uet.pk", "assistant",
         os.getenv("BOOTSTRAP_ASSISTANT_PASSWORD") or legacy_password),
        ("Umer", "umer@uet.pk", "admin",
         os.getenv("BOOTSTRAP_ADMIN_PASSWORD") or legacy_password),
    ):
        if password and not User.query.filter_by(email=email).first():
            db.session.add(User(
                name=name, email=email, role=role,
                password_hash=generate_password_hash(password),
            ))
    db.session.commit()


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        seed_database()
    app.run(debug=os.getenv("FLASK_DEBUG") == "1", port=5000)
