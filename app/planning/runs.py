"""Plan hesabının seçimi (K-177 b, K-207, K-208): okuma ekranları seçili senaryonun en son biten planını gösterir.

Çalışma katmanı yoktur (K-207): plan senaryoya bağlıdır. "Plan versiyonu" kutusu gelince (8.2) eski bir plan da seçilebilecek; o güne kadar
her zaman en son biten plan okunur. Plan tablolarındaki ilişkili alanlar bu plan hesabının veri versiyonuyla çözülür (K-202).
"""
import sqlalchemy as sa
from sqlalchemy.orm import Session

DONE = "Bitti"


def latest(session: Session, scenario_definition_id: int) -> tuple[int, int] | None:
    """Senaryonun en son biten plan hesabı: (plan hesabı, veri versiyonu); yoksa None."""
    row = session.execute(sa.text(
        "SELECT TOP 1 Id, DataVersionId FROM planning.PlanRun WHERE ScenarioDefinitionId = :s AND Status = :done "
        "ORDER BY COALESCE(EndedAt, StartedAt) DESC, Id DESC"), {"s": scenario_definition_id, "done": DONE}).first()
    return (int(row.Id), int(row.DataVersionId)) if row else None


def finished(session: Session, scenario_definition_id: int, limit: int = 20) -> list[dict]:
    """Senaryonun biten plan hesapları, yeniden eskiye (karşılaştırma penceresi, K-225)."""
    rows = session.execute(sa.text(
        f"SELECT TOP {int(limit)} Id, DataVersionId, StartedAt, EndedAt FROM planning.PlanRun WHERE ScenarioDefinitionId = :s AND Status = :done "
        "ORDER BY COALESCE(EndedAt, StartedAt) DESC, Id DESC"), {"s": scenario_definition_id, "done": DONE}).mappings().all()
    return [dict(r) for r in rows]


def previous(session: Session, scenario_definition_id: int) -> tuple[int, int] | None:
    """En son biten plandan bir önceki biten koşu (karşılaştırmada "Önceki plan", K-225; göreli: yeni koşu bitince kayar)."""
    found = finished(session, scenario_definition_id, 2)
    return (int(found[1]["Id"]), int(found[1]["DataVersionId"])) if len(found) > 1 else None
