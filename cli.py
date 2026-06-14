"""
CLI for scheduled jobs and demo setup.

Usage:
  python cli.py seed_demo_device
  python cli.py run_job detect_disconnected
  python cli.py run_job retry_sync
  python cli.py run_job daily_summary [--date YYYY-MM-DD]
  python cli.py run_job clean_old_readings
"""
import argparse
import datetime
import sys

from app import create_app
from extensions import db
from models import Device
from scheduler import jobs

DEMO_DEVICE_ID = "ESP32_001"
DEMO_PATIENT_ID = 15
DEMO_API_KEY = "change-me-in-production"


def seed_demo_device():
    device = Device.query.filter_by(device_id=DEMO_DEVICE_ID).first()
    if device:
        device.patient_id = DEMO_PATIENT_ID
        device.api_key_hash = Device.hash_token(DEMO_API_KEY)
        device.is_active = True
        action = "Updated"
    else:
        device = Device(
            device_id=DEMO_DEVICE_ID,
            patient_id=DEMO_PATIENT_ID,
            api_key_hash=Device.hash_token(DEMO_API_KEY),
            is_active=True,
            notes="Auto-seeded demo device",
        )
        db.session.add(device)
        action = "Created"
    db.session.commit()
    print(f"{action} device: {DEMO_DEVICE_ID} (patient={DEMO_PATIENT_ID})")
    print(f"API Key: {DEMO_API_KEY}")
    print(f"Add X-Device-Token: {DEMO_API_KEY} to ESP32 firmware.")


def main():
    parser = argparse.ArgumentParser(description="PsyMed Edge Server CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("seed_demo_device")

    job_parser = sub.add_parser("run_job")
    job_parser.add_argument("job", choices=[
        "detect_disconnected", "retry_sync", "daily_summary", "clean_old_readings"
    ])
    job_parser.add_argument("--date", type=str, default=None)

    args = parser.parse_args()
    app = create_app()

    with app.app_context():
        if args.command == "seed_demo_device":
            seed_demo_device()
        elif args.command == "run_job":
            if args.job == "detect_disconnected":
                jobs.detect_disconnected_devices()
                print("detect_disconnected completed")
            elif args.job == "retry_sync":
                results = jobs.retry_sync()
                print(f"retry_sync completed: {results}")
            elif args.job == "daily_summary":
                target = None
                if args.date:
                    try:
                        target = datetime.date.fromisoformat(args.date)
                    except ValueError:
                        print("Invalid date format. Use YYYY-MM-DD.", file=sys.stderr)
                        sys.exit(1)
                summaries = jobs.generate_daily_summaries(target)
                print(f"Generated {len(summaries)} summaries")
            elif args.job == "clean_old_readings":
                deleted = jobs.clean_old_readings()
                print(f"Deleted {deleted} old readings")


if __name__ == "__main__":
    main()
