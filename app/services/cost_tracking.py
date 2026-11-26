from app.core.database import SessionLocal
from app.models import CostLog


def log_ai_call(
    operation: str,
    model_name: str,
    duration_ms: int,
    success: bool,
    details: dict | None = None,
) -> None:
    db = SessionLocal()

    try:
        record = CostLog(
            operation=operation,
            model_name=model_name,
            estimated_cost_usd=0.0,
            duration_ms=duration_ms,
            success=success,
            details=details or {},
        )
        db.add(record)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
