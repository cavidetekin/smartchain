"""İş kuyruğu işlemleri (fonksiyon 47, 93; K-67, K-68).

Her yazma işlevi kendi işlemini (transaction) tamamlar. Çalışmaya alma ve takılan işi geri alma
uygulama kilidiyle (sp_getapplock) sıraya konur; böylece aynı anda istek gelse de kanal sınırı aşılmaz.
Okuma işlevleri işi dict olarak döndürür; alanlar adm.Job adlarıyla, ek olarak QueuePosition,
DurationSeconds ve IsStale (kalp atışı eşiği aşıldı mı).
"""
import json
import logging
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from . import events
from .constants import (CHANNEL_NIGHT, CHANNELS, JOB_TYPES, STATUS_CANCELLED, STATUS_DONE,
                        STATUS_FAILED, STATUS_QUEUED, STATUS_RUNNING, TYPE_EXPORT, TYPE_TRANSFER)
from .settings import JobSettings

log = logging.getLogger("smartchain.jobs")

LOCK_TIMEOUT_MS = 10_000
STALE_PROGRESS = "Yanıt vermedi, yeniden sıraya alındı"
STALE_ERROR = "İş yanıt vermedi; deneme hakkı bitti."
STALE_EVENT = "yanıt vermedi"
CRASH_EVENT = "süreci beklenmedik bitti"
SUPPORT_NAME = "Smartchain"  # System owner'ın işinde kullanıcı adı yerine (K-101, K-107)
CRASH_PROGRESS = "İş süreci beklenmedik bitti, yeniden sıraya alındı"
CRASH_ERROR = "İş süreci beklenmedik bitti; deneme hakkı bitti."

# Sıra numarası kanal içinde: önce öncelik (büyük önce), sonra istek sırası (Id).
JOB_SELECT = """
WITH q AS (
    SELECT Id, ROW_NUMBER() OVER (PARTITION BY Channel ORDER BY ISNULL(Priority, 0) DESC, Id) AS QueuePosition
    FROM adm.Job WHERE Status = :queued
)
SELECT j.Id, j.JobType, j.Summary, j.Channel, j.Priority, j.Status, j.RequestedBy, j.Payload, j.Progress,
       j.HeartbeatAt, j.Attempt, j.ErrorText, j.CreatedAt, j.StartedAt, j.EndedAt, j.UpdatedAt,
       j.CancelReason, j.DismissedAt, j.Result, q.QueuePosition, u.Role AS RequestedByRole,
       CASE WHEN u.Role = N'System owner' THEN :support ELSE COALESCE(u.FullName, u.UserName) END AS RequestedByName,
       CASE WHEN c.Role = N'System owner' THEN :support ELSE COALESCE(c.FullName, c.UserName) END AS CancelledByName,
       DATEDIFF(second, j.StartedAt, ISNULL(j.EndedAt, SYSUTCDATETIME())) AS DurationSeconds,
       (SELECT d.Name FROM planning.PlanRun r JOIN param.ScenarioDefinition d ON d.Id = r.ScenarioDefinitionId
        WHERE r.Id = TRY_CAST(JSON_VALUE(j.Payload, '$.plan_run_id') AS bigint)) AS ScenarioName,  -- plan hesabı işinde senaryo (K-177)
       CAST(CASE WHEN j.Status = :running
                  AND j.HeartbeatAt < DATEADD(second, -1 * :timeout, SYSUTCDATETIME())
                 THEN 1 ELSE 0 END AS bit) AS IsStale
FROM adm.Job j LEFT JOIN q ON q.Id = j.Id LEFT JOIN adm.AppUser u ON u.Id = j.RequestedBy
     LEFT JOIN adm.AppUser c ON c.Id = j.CancelledBy
"""


class JobNotFound(LookupError):
    pass


class JobNotCancellable(Exception):
    def __init__(self, status: str):
        super().__init__(status)
        self.status = status


class JobNotPrioritizable(Exception):
    pass


def _select(session: Session, settings: JobSettings, where: str, params: dict, order: str = "j.Id") -> list[dict]:
    sql = f"{JOB_SELECT} WHERE {where} ORDER BY {order}"
    params = {"queued": STATUS_QUEUED, "running": STATUS_RUNNING, "support": SUPPORT_NAME,
              "timeout": settings.heartbeat_timeout_seconds, **params}
    return [dict(r) for r in session.execute(text(sql), params).mappings()]


def _deadlock(exc: DBAPIError) -> bool:
    """SQL Server kilitlenme kurbanı (1205, SQLSTATE 40001)."""
    text_ = str(getattr(exc, "orig", exc))
    return "1205" in text_ or "40001" in text_


def _read(session: Session, settings: JobSettings, where: str, params: dict, order: str = "j.Id") -> list[dict]:
    """Yalnız okuyan kuyruk sorgusu (iş durumu, liste, değişenler). Kilitlenme kurbanı olursa (1205; ör. okuma, iş sürecinin yazdığı satırla
    çakıştı) bir kez yeniden denenir (K-217): SQL Server işlemi zaten geri almıştır, oturum geri alınıp sorgu tekrarlanır; ikincisi de düşerse hata
    çağırana gider. Kilit tutan yazma işlemlerinde kullanılmaz (geri alış kilidi de bırakırdı)."""
    try:
        return _select(session, settings, where, params, order)
    except DBAPIError as exc:
        if not _deadlock(exc):
            raise
        log.warning("İş kuyruğu okuması kilitlenme kurbanı oldu (1205); bir kez yeniden deneniyor")
        session.rollback()
        return _select(session, settings, where, params, order)


def _lock(session: Session) -> None:
    """Kuyruk kilidi; işlem (transaction) bitince kendiliğinden bırakılır."""
    result = session.execute(text(
        "DECLARE @r int; "
        "EXEC @r = sp_getapplock @Resource = N'adm.Job', @LockMode = 'Exclusive', "
        "@LockOwner = 'Transaction', @LockTimeout = :ms; SELECT @r"), {"ms": LOCK_TIMEOUT_MS}).scalar()
    if result is None or result < 0:
        raise TimeoutError(f"İş kuyruğu kilidi alınamadı (sp_getapplock {result})")


def _touch_queued(session: Session, channel: str) -> None:
    """Sıradaki işlerin sıra numarası değişti; UpdatedAt'i yenile ki sahiplerine bildirim gitsin (K-69)."""
    session.execute(text("UPDATE adm.Job SET UpdatedAt = SYSUTCDATETIME() WHERE Channel = :ch AND Status = :queued"),
                    {"ch": channel, "queued": STATUS_QUEUED})


def db_now(session: Session) -> datetime:
    return session.execute(text("SELECT SYSUTCDATETIME()")).scalar_one()


def enqueue(session: Session, job_type: str, channel: str, requested_by: int | None = None,
            payload: dict | None = None, priority: int | None = None, summary: str | None = None, commit: bool = True) -> int:
    """İşi 'Sırada' olarak yazar, Id döndürür. summary: iş türünün yazdığı kısa özet (K-107).
    commit=False: çağıran birden çok işi tek işlemde yazar (motor yarım grubu almaz)."""
    if job_type not in JOB_TYPES:
        raise ValueError(f"Bilinmeyen iş türü: {job_type}")
    if channel not in CHANNELS:
        raise ValueError(f"Bilinmeyen kanal: {channel}")
    job_id = session.execute(text(
        "INSERT INTO adm.Job (JobType, Summary, Channel, Priority, Status, RequestedBy, Payload, Attempt, CreatedAt, UpdatedAt) "
        "OUTPUT inserted.Id "
        "VALUES (:type, :summary, :ch, :prio, :queued, :by, :payload, 0, SYSUTCDATETIME(), SYSUTCDATETIME())"),
        {"type": job_type, "summary": summary[:200] if summary else None, "ch": channel, "prio": priority, "queued": STATUS_QUEUED, "by": requested_by,
         "payload": json.dumps(payload, ensure_ascii=False) if payload is not None else None}).scalar_one()
    if commit:
        session.commit()
    log.info("İş %s sıraya girdi: %s / %s", job_id, job_type, channel)
    return job_id


def claim_next(session: Session, channel: str, settings: JobSettings) -> dict | None:
    """Kanalda yer varsa sıradaki işi 'Çalışıyor' yapıp döndürür; yer ya da iş yoksa None (K-68)."""
    try:
        _lock(session)
        running = session.execute(text("SELECT COUNT(*) FROM adm.Job WHERE Channel = :ch AND Status = :running"),
                                  {"ch": channel, "running": STATUS_RUNNING}).scalar_one()
        if running >= settings.limit(channel):
            session.rollback()
            return None
        job_id = session.execute(text(
            "UPDATE adm.Job SET Status = :running, StartedAt = SYSUTCDATETIME(), EndedAt = NULL, "
            "HeartbeatAt = SYSUTCDATETIME(), Attempt = ISNULL(Attempt, 0) + 1, Progress = NULL, ErrorText = NULL, "
            "UpdatedAt = SYSUTCDATETIME() "
            "OUTPUT inserted.Id "
            "WHERE Id = (SELECT TOP 1 Id FROM adm.Job WHERE Channel = :ch AND Status = :queued "
            "            ORDER BY ISNULL(Priority, 0) DESC, Id)"),
            {"running": STATUS_RUNNING, "queued": STATUS_QUEUED, "ch": channel}).scalar()
        if job_id is None:
            session.rollback()
            return None
        _touch_queued(session, channel)
        session.commit()
    except Exception:
        session.rollback()
        raise
    log.info("İş %s çalışmaya alındı (%s)", job_id, channel)
    return get_job(session, job_id, settings)


def heartbeat(session: Session, job_id: int, attempt: int, progress: str | None = None) -> bool:
    """Yaşam sinyali. İlerleme verilirse bildirim de gider. False: iş artık bu denemenin değil (iptal, geri alındı)."""
    if progress is None:
        sql = "UPDATE adm.Job SET HeartbeatAt = SYSUTCDATETIME() "
    else:
        sql = "UPDATE adm.Job SET HeartbeatAt = SYSUTCDATETIME(), Progress = :progress, UpdatedAt = SYSUTCDATETIME() "
    row = session.execute(text(sql + "OUTPUT inserted.Id WHERE Id = :id AND Status = :running AND Attempt = :attempt"),
                          {"id": job_id, "attempt": attempt, "running": STATUS_RUNNING, "progress": progress}).first()
    session.commit()
    return row is not None


def set_progress(session: Session, job_id: int, attempt: int, progress: str) -> bool:
    """Yalnız ilerleme (adım geçişi); kalp atışını motor servisi yazar (K-71). False: iş artık bu denemenin değil."""
    row = session.execute(text(
        "UPDATE adm.Job SET Progress = :progress, UpdatedAt = SYSUTCDATETIME() "
        "OUTPUT inserted.Id WHERE Id = :id AND Status = :running AND Attempt = :attempt"),
        {"progress": progress, "id": job_id, "attempt": attempt, "running": STATUS_RUNNING}).first()
    session.commit()
    return row is not None


def _end(session: Session, job_id: int, attempt: int, status: str, error: str | None, commit: bool) -> bool:
    # Satır sayısı yerine OUTPUT: bağlantıdaki NOCOUNT ayarından bağımsız doğrulama.
    ok = session.execute(text(
        "UPDATE adm.Job SET Status = :status, EndedAt = SYSUTCDATETIME(), ErrorText = :error, "
        "UpdatedAt = SYSUTCDATETIME() OUTPUT inserted.Id WHERE Id = :id AND Status = :running AND Attempt = :attempt"),
        {"status": status, "error": error, "id": job_id, "attempt": attempt,
         "running": STATUS_RUNNING}).first() is not None
    if commit:
        session.commit()
    if not ok:
        log.warning("İş %s (deneme %s) %s yapılamadı: artık çalışmıyor", job_id, attempt, status)
    return ok


def finish(session: Session, job_id: int, attempt: int, progress: str | None = None, commit: bool = True) -> bool:
    """İşi Bitti yapar. commit=False: çağıran başka yazmalarla birlikte tek işlemde commit eder (motor, K-70)."""
    if progress is not None:
        session.execute(text("UPDATE adm.Job SET Progress = :p WHERE Id = :id AND Status = :running AND Attempt = :a"),
                        {"p": progress, "id": job_id, "a": attempt, "running": STATUS_RUNNING})
    return _end(session, job_id, attempt, STATUS_DONE, None, commit)


def fail(session: Session, job_id: int, attempt: int, error: str, commit: bool = True) -> bool:
    """İşi Hata yapar ve sistem olayını aynı işlemde yazar (K-106)."""
    ok = _end(session, job_id, attempt, STATUS_FAILED, error, commit=False)
    if ok:
        job_type = session.execute(text("SELECT JobType FROM adm.Job WHERE Id = :id"), {"id": job_id}).scalar()
        events.record(session, events.COMPONENT_EXPORT if job_type == TYPE_EXPORT else events.COMPONENT_ENGINE,
                      f"İş #{job_id}: {error}", "İş hata ile bitti", job_id=job_id, detail=f"{job_type} · deneme {attempt}")
    if commit:
        session.commit()
    return ok


def dismiss(session: Session, job_id: int) -> None:
    """Kullanıcı bildirimi kapattı (K-132); yeniden çıkmaz."""
    session.execute(text("UPDATE adm.Job SET DismissedAt = COALESCE(DismissedAt, SYSUTCDATETIME()) WHERE Id = :id"), {"id": job_id})
    session.commit()


def cancel(session: Session, job_id: int, reason: str | None = None, cancelled_by: int | None = None, commit: bool = True) -> None:
    """Sıradaki işi iptal eder. Çalışan iş ve Aktarım işi iptal edilmez (K-107; durdurma motorda, fonksiyon 93/34)."""
    try:
        row = session.execute(text(
            "UPDATE adm.Job SET Status = :cancelled, EndedAt = SYSUTCDATETIME(), UpdatedAt = SYSUTCDATETIME(), "
            "CancelReason = :reason, CancelledBy = :by "
            "OUTPUT inserted.Channel WHERE Id = :id AND Status = :queued AND JobType <> :load"),
            {"cancelled": STATUS_CANCELLED, "id": job_id, "queued": STATUS_QUEUED, "load": TYPE_TRANSFER,
             "reason": reason, "by": cancelled_by}).first()
        if row is None:
            status = session.execute(text("SELECT Status FROM adm.Job WHERE Id = :id"), {"id": job_id}).scalar()
            session.rollback()
            if status is None:
                raise JobNotFound(job_id)
            raise JobNotCancellable(status)
        _touch_queued(session, row.Channel)
        if commit:
            session.commit()
    except (JobNotFound, JobNotCancellable):
        raise
    except Exception:
        session.rollback()
        raise
    log.info("İş %s iptal edildi", job_id)


def prioritize(session: Session, job_id: int, commit: bool = True) -> None:
    """Sıradaki işi kanalında öne alır: öncelik kanaldaki en yüksek + 1 (K-107). Gece kanalında öne alma yoktur."""
    try:
        _lock(session)
        row = session.execute(text("SELECT Status, Channel FROM adm.Job WHERE Id = :id"), {"id": job_id}).first()
        if row is None:
            raise JobNotFound(job_id)
        if row.Status != STATUS_QUEUED or row.Channel == CHANNEL_NIGHT:
            raise JobNotPrioritizable(job_id)
        session.execute(text(
            "UPDATE adm.Job SET Priority = (SELECT ISNULL(MAX(ISNULL(Priority, 0)), 0) + 1 FROM adm.Job "
            "                               WHERE Channel = :ch AND Status = :queued) WHERE Id = :id"),
            {"ch": row.Channel, "queued": STATUS_QUEUED, "id": job_id})
        _touch_queued(session, row.Channel)
        if commit:
            session.commit()
    except Exception:
        session.rollback()
        raise
    log.info("İş %s öne alındı", job_id)


def _requeue_where(session: Session, settings: JobSettings, where: str, params: dict,
                   progress: str, error: str, event: str) -> list:
    """Çalışan işi geri alır: deneme hakkı varsa Sırada, yoksa Hata (K-67). Kuyruk kilidiyle, tek işlemde; olay da aynı işlemde (K-106)."""
    try:
        _lock(session)
        rows = session.execute(text(
            "UPDATE adm.Job SET "
            "  Status = CASE WHEN ISNULL(Attempt, 0) < :max THEN :queued ELSE :failed END, "
            "  StartedAt = CASE WHEN ISNULL(Attempt, 0) < :max THEN NULL ELSE StartedAt END, "
            "  EndedAt = CASE WHEN ISNULL(Attempt, 0) < :max THEN NULL ELSE SYSUTCDATETIME() END, "
            "  Progress = CASE WHEN ISNULL(Attempt, 0) < :max THEN :progress ELSE Progress END, "
            "  ErrorText = CASE WHEN ISNULL(Attempt, 0) < :max THEN NULL ELSE :error END, "
            "  UpdatedAt = SYSUTCDATETIME() "
            f"OUTPUT inserted.Id, inserted.Channel, inserted.Status, inserted.Attempt, inserted.JobType WHERE Status = :running AND {where}"),
            {"max": settings.max_attempts, "queued": STATUS_QUEUED, "failed": STATUS_FAILED,
             "progress": progress, "error": error, "running": STATUS_RUNNING, **params}).all()
        for channel in {r.Channel for r in rows}:
            _touch_queued(session, channel)
        for r in rows:
            again = r.Status == STATUS_QUEUED
            events.record(session, events.COMPONENT_QUEUE, f"İş #{r.Id} {event}",
                          f"Yeniden sıraya alındı (deneme {r.Attempt} / {settings.max_attempts})" if again else "Deneme hakkı bitti",
                          resolved=again, job_id=r.Id, detail=f"{r.JobType} · deneme {r.Attempt}")
        session.commit()
    except Exception:
        session.rollback()
        raise
    return rows


def requeue_stale(session: Session, settings: JobSettings) -> list[int]:
    """Kalp atışı eşiği aşılan işleri geri alır (K-67)."""
    rows = _requeue_where(session, settings,
                          "(HeartbeatAt IS NULL OR HeartbeatAt < DATEADD(second, -1 * :timeout, SYSUTCDATETIME()))",
                          {"timeout": settings.heartbeat_timeout_seconds}, STALE_PROGRESS, STALE_ERROR, STALE_EVENT)
    for r in rows:
        log.warning("İş %s yanıt vermedi → %s", r.Id, r.Status)
    return [r.Id for r in rows]


def requeue(session: Session, job_id: int, attempt: int, settings: JobSettings) -> str | None:
    """İş süreci beklenmedik bitti (K-71): işi hemen geri alır. Yeni durumu döndürür; iş artık bu denemenin değilse None."""
    rows = _requeue_where(session, settings, "Id = :id AND Attempt = :attempt", {"id": job_id, "attempt": attempt},
                          CRASH_PROGRESS, CRASH_ERROR, CRASH_EVENT)
    if not rows:
        return None
    log.warning("İş %s (deneme %s) süreci beklenmedik bitti → %s", job_id, attempt, rows[0].Status)
    return rows[0].Status


def get_job(session: Session, job_id: int, settings: JobSettings) -> dict | None:
    rows = _read(session, settings, "j.Id = :id", {"id": job_id})
    return rows[0] if rows else None


def list_jobs(session: Session, settings: JobSettings, user_id: int | None = None) -> list[dict]:
    """Çalışan, sıradaki ve son 24 saatte biten işler: önce çalışan, sonra sıra, sonra en son biten."""
    where = ("(j.Status IN (:queued, :running) "
             " OR j.EndedAt >= DATEADD(hour, -24, SYSUTCDATETIME()))")
    params = {}
    if user_id is not None:
        where += " AND j.RequestedBy = :user"
        params["user"] = user_id
    order = ("CASE j.Status WHEN :running THEN 0 WHEN :queued THEN 1 ELSE 2 END, "
             "j.Channel, q.QueuePosition, j.EndedAt DESC, j.Id DESC")
    return _read(session, settings, where, params, order)


def changed_since(session: Session, settings: JobSettings, since: datetime) -> list[dict]:
    return _read(session, settings, "j.UpdatedAt > :since", {"since": since}, "j.UpdatedAt, j.Id")


def counters(session: Session, settings: JobSettings) -> dict:
    """Kanal başına çalışan, sıradaki ve sınır (ör. etkileşim 2 / 3)."""
    rows = session.execute(text(
        "SELECT Channel, Status, COUNT(*) AS N FROM adm.Job WHERE Status IN (:queued, :running) "
        "GROUP BY Channel, Status"), {"queued": STATUS_QUEUED, "running": STATUS_RUNNING}).all()
    result = {ch: {"running": 0, "queued": 0, "limit": settings.limit(ch)} for ch in CHANNELS}
    for ch, status, n in rows:
        if ch in result:
            result[ch]["running" if status == STATUS_RUNNING else "queued"] = n
    return result

