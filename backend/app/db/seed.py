import argparse

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import DeviceStatus, GPUDevice, GPUModel
from app.db.session import build_engine

FIXTURE_VERSION = "inventory-v1"
# model, stable identifier prefix, per-device memory, available, in use, maintenance
FIXTURE = (
    ("NVIDIA A100", "A100", 80, 2, 2, 0),
    ("NVIDIA L40S", "L40S", 48, 3, 3, 0),
    ("NVIDIA RTX 4090", "RTX4090", 24, 2, 1, 0),
    ("NVIDIA H100", "H100", 80, 1, 0, 1),
    ("NVIDIA A40", "A40", 48, 2, 2, 0),
)


def seed_inventory(session: Session) -> None:
    """Insert missing fixture records without resetting existing values; caller commits."""
    for model, prefix, memory, available, in_use, maintenance in FIXTURE:
        session.execute(
            insert(GPUModel)
            .values(manufacturer="NVIDIA", model=model, memory_gb=memory)
            .on_conflict_do_nothing(index_elements=[GPUModel.model])
        )
        model_id = session.scalar(select(GPUModel.id).where(GPUModel.model == model))
        statuses = (
            [DeviceStatus.AVAILABLE] * available
            + [DeviceStatus.IN_USE] * in_use
            + [DeviceStatus.MAINTENANCE] * maintenance
        )
        for index, status in enumerate(statuses, start=1):
            session.execute(
                insert(GPUDevice)
                .values(model_id=model_id, identifier=f"{prefix}-{index:02}", status=status)
                .on_conflict_do_nothing(index_elements=[GPUDevice.identifier])
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the simulated development inventory.")
    parser.add_argument(
        "--reset", action="store_true", help="Erase inventory before restoring fixture."
    )
    parser.add_argument("--confirm-reset", help="Required literal: RESET_SIMULATED_INVENTORY")
    args = parser.parse_args()
    if args.reset and args.confirm_reset != "RESET_SIMULATED_INVENTORY":
        parser.error("--reset requires --confirm-reset RESET_SIMULATED_INVENTORY")
    engine = build_engine(Settings().database_url.get_secret_value())
    try:
        with Session(engine) as session, session.begin():
            if args.reset:
                session.execute(delete(GPUDevice))
                session.execute(delete(GPUModel))
            seed_inventory(session)
        print(f"Seed complete: {FIXTURE_VERSION}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
