"""Flask application factory."""
import logging
from flask import Flask
from flask_cors import CORS
from config import Config
from extensions import db
from routes import iot_bp, sync_bp, health_bp


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    logging.basicConfig(
        level=logging.DEBUG if app.config["DEBUG"] else logging.INFO,
        format="%(levelname)s %(asctime)s %(module)s %(message)s",
    )

    CORS(app)
    db.init_app(app)

    app.register_blueprint(iot_bp)
    app.register_blueprint(sync_bp)
    app.register_blueprint(health_bp)

    with app.app_context():
        db.create_all()

    return app
