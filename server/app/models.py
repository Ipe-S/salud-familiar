import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    Numeric,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

CHILE_TIMEZONES = ("America/Santiago", "America/Punta_Arenas", "America/Coyhaique", "Pacific/Easter")

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


def uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )


def created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class Member(Base):
    __tablename__ = "member"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(Text)
    relationship: Mapped[str] = mapped_column(Text)
    birth_date: Mapped[date] = mapped_column(Date)
    run: Mapped[str | None] = mapped_column(Text, unique=True)
    timezone: Mapped[str] = mapped_column(Text, server_default="America/Santiago")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class Account(Base):
    __tablename__ = "account"
    __table_args__ = (CheckConstraint("status IN ('activa', 'desactivada')", name="status"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    username: Mapped[str] = mapped_column(Text, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id"), unique=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    status: Mapped[str] = mapped_column(Text, server_default="activa")
    created_at: Mapped[datetime] = created_at()


class AccessGrant(Base):
    __tablename__ = "access_grant"
    __table_args__ = (
        UniqueConstraint("account_id", "member_id"),
        CheckConstraint("level IN ('ver', 'gestionar')", name="level"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"))
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    level: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()


class Device(Base):
    __tablename__ = "device"

    id: Mapped[uuid.UUID] = uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(Text)
    push_token: Mapped[str | None] = mapped_column(Text)
    app_version: Mapped[str | None] = mapped_column(Text)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class AuditEvent(Base):
    """Sin claves foráneas: el historial se conserva aunque se elimine la cuenta o el integrante.
    Un trigger impide modificarlo o borrarlo (migración 0004)."""

    __tablename__ = "audit_event"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    account_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    member_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), index=True)
    action: Mapped[str] = mapped_column(Text)
    resource: Mapped[str] = mapped_column(Text)
    resource_id: Mapped[str | None] = mapped_column(Text)
    old_values: Mapped[dict | None] = mapped_column(JSONB)
    new_values: Mapped[dict | None] = mapped_column(JSONB)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LoginThrottle(Base):
    """Intentos fallidos por nombre de usuario, exista o no la cuenta, para no revelar cuáles existen."""

    __tablename__ = "login_throttle"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    failed_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AccessToken(Base):
    __tablename__ = "access_token"

    token_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("device.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RefreshToken(Base):
    __tablename__ = "refresh_token"

    token_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("device.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RecoveryCode(Base):
    __tablename__ = "recovery_code"

    id: Mapped[uuid.UUID] = uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class HealthCoverage(Base):
    """Previsión de salud. La vigente es la de fecha de inicio más reciente; las anteriores quedan como historial."""

    __tablename__ = "health_coverage"
    __table_args__ = (
        CheckConstraint("kind IN ('fonasa', 'isapre', 'ffaa', 'particular', 'otra')", name="kind"),
        CheckConstraint("kind <> 'fonasa' OR (fonasa_tier IS NOT NULL AND fonasa_tier IN ('A', 'B', 'C', 'D'))", name="fonasa_tier"),
        CheckConstraint("kind <> 'isapre' OR isapre_name IS NOT NULL", name="isapre_name"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    fonasa_tier: Mapped[str | None] = mapped_column(Text)
    isapre_name: Mapped[str | None] = mapped_column(Text)
    plan: Mapped[str | None] = mapped_column(Text)
    detail: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = created_at()


class SupplementaryInsurance(Base):
    __tablename__ = "supplementary_insurance"

    id: Mapped[uuid.UUID] = uuid_pk()
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    insurer: Mapped[str] = mapped_column(Text)
    plan: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()


CENTER_KINDS = (
    "cesfam", "cecosf", "posta", "sapu_sar", "cosam", "hospital",
    "crs_cdt", "clinica", "centro_privado", "laboratorio", "farmacia",
)


class HealthCenter(Base):
    __tablename__ = "health_center"
    __table_args__ = (CheckConstraint(f"kind IN {CENTER_KINDS}", name="kind"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()


class MemberHealthCenter(Base):
    __tablename__ = "member_health_center"

    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), primary_key=True)
    center_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("health_center.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class Invitation(Base):
    __tablename__ = "invitation"

    id: Mapped[uuid.UUID] = uuid_pk()
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class DeletionRequest(Base):
    """Primer paso de la eliminación definitiva; la confirmación es un paso separado."""

    __tablename__ = "deletion_request"

    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), primary_key=True)
    code_hash: Mapped[str] = mapped_column(Text)
    requested_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Notice(Base):
    """Aviso dentro de la app. Guarda solo el tipo, el integrante y el registro; el texto se arma al leerlo.
    `resource_id` identifica el registro y el momento (por ejemplo, una atención y su recordatorio)."""

    __tablename__ = "notice"
    __table_args__ = (
        Index("uq_notice_integrante", "account_id", "member_id", "kind", unique=True,
              postgresql_where=text("resource_id IS NULL AND member_id IS NOT NULL")),
        Index("uq_notice_recurso", "account_id", "kind", "resource_id", unique=True,
              postgresql_where=text("resource_id IS NOT NULL")),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"))
    member_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    resource_id: Mapped[str | None] = mapped_column(Text)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class BackupRun(Base):
    """Resultado de cada respaldo. `error` es un código corto, nunca un mensaje con datos."""

    __tablename__ = "backup_run"
    __table_args__ = (CheckConstraint("destination IN ('local', 'externo')", name="destination"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    destination: Mapped[str] = mapped_column(Text)
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ok: Mapped[bool] = mapped_column(Boolean)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    integrity_ok: Mapped[bool | None] = mapped_column(Boolean)
    error: Mapped[str | None] = mapped_column(Text)


EVENT_KINDS = ("control", "consulta", "terapia", "examen", "procedimiento", "dental", "vacuna", "urgencia")
EVENT_STATUSES = (
    "por_agendar", "lista_espera", "agendada", "confirmada",
    "realizada", "inasistencia", "cancelada", "reprogramada",
)
SERIES_KINDS = ("kinesiologia", "fonoaudiologia", "terapia_ocupacional", "psicologia", "otra")


def version_column() -> Mapped[int]:
    return mapped_column(Integer, server_default=text("1"))


class TherapySeries(Base):
    __tablename__ = "therapy_series"
    __table_args__ = (
        CheckConstraint(f"kind IN {SERIES_KINDS}", name="kind"),
        CheckConstraint("sessions_prescribed > 0", name="sessions_prescribed"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    sessions_prescribed: Mapped[int] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = version_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class CareEvent(Base):
    """Atención de salud. Los instantes se guardan en UTC junto con la zona del lugar (design D8)."""

    __tablename__ = "care_event"
    __table_args__ = (
        CheckConstraint(f"kind IN {EVENT_KINDS}", name="kind"),
        CheckConstraint(f"status IN {EVENT_STATUSES}", name="status"),
        CheckConstraint("modality IN ('presencial', 'telemedicina')", name="modality"),
        CheckConstraint(
            "status NOT IN ('agendada', 'confirmada', 'reprogramada', 'realizada') OR starts_at IS NOT NULL",
            name="starts_at",
        ),
        CheckConstraint("duration_minutes > 0", name="duration_minutes"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    specialty: Mapped[str | None] = mapped_column(Text)
    center_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("health_center.id", ondelete="SET NULL"))
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, server_default=text("60"))
    timezone: Mapped[str] = mapped_column(Text, server_default="America/Santiago")
    modality: Mapped[str] = mapped_column(Text, server_default="presencial")
    professional: Mapped[str | None] = mapped_column(Text)
    requires_companion: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    companion_account_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("account.id", ondelete="SET NULL"), index=True)
    preparation: Mapped[str | None] = mapped_column(Text)
    preparation_starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    items_to_bring: Mapped[str | None] = mapped_column(Text)
    issued_on: Mapped[date | None] = mapped_column(Date)
    due_on: Mapped[date | None] = mapped_column(Date)
    reminder_minutes: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))
    series_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("therapy_series.id", ondelete="SET NULL"), index=True)
    notes: Mapped[str | None] = mapped_column(Text)
    result_expected_on: Mapped[date | None] = mapped_column(Date)
    result_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    private: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    version: Mapped[int] = version_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = created_at()


class CareEventShare(Base):
    """Cuentas que el titular eligió para ver una atención privada."""

    __tablename__ = "care_event_share"

    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("care_event.id", ondelete="CASCADE"), primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"), primary_key=True)


MEDICATION_STATUSES = ("activo", "suspendido", "terminado")
DOSE_STATUSES = ("tomada", "pospuesta", "omitida")
STOCK_KINDS = ("retiro", "compra", "toma", "ajuste", "perdida")


class Medication(Base):
    """Tratamiento vigente. El horario es una regla local (design D3); las versiones anteriores
    quedan en medication_version."""

    __tablename__ = "medication"
    __table_args__ = (
        CheckConstraint(f"status IN {MEDICATION_STATUSES}", name="status"),
        CheckConstraint("units_per_dose > 0", name="units_per_dose"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(Text)
    active_ingredient: Mapped[str | None] = mapped_column(Text)
    presentation: Mapped[str | None] = mapped_column(Text)
    dose_text: Mapped[str] = mapped_column(Text)
    units_per_dose: Mapped[float] = mapped_column(Numeric(8, 2), server_default=text("1"))
    route: Mapped[str | None] = mapped_column(Text)
    critical: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    instructions: Mapped[str | None] = mapped_column(Text)
    schedule: Mapped[dict] = mapped_column(JSONB)
    timezone: Mapped[str] = mapped_column(Text, server_default="America/Santiago")
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)
    permanent: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    low_stock_days: Mapped[int] = mapped_column(Integer, server_default=text("7"))
    escalate_first_minutes: Mapped[int] = mapped_column(Integer, server_default=text("30"))
    escalate_next_minutes: Mapped[int] = mapped_column(Integer, server_default=text("60"))
    status: Mapped[str] = mapped_column(Text, server_default="activo")
    status_reason: Mapped[str | None] = mapped_column(Text)
    status_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    version: Mapped[int] = version_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = created_at()


class MedicationVersion(Base):
    """Copia del tratamiento antes de cada cambio de dosis, horario o estado."""

    __tablename__ = "medication_version"

    medication_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medication.id", ondelete="CASCADE"), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot: Mapped[dict] = mapped_column(JSONB)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Dose(Base):
    """Registro de una toma. El id es determinista (medicamento + fecha + hora), igual en el teléfono."""

    __tablename__ = "dose"
    __table_args__ = (CheckConstraint(f"status IN {DOSE_STATUSES}", name="status"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    medication_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medication.id", ondelete="CASCADE"), index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(Text)
    postponed_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    registered_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class StockMovement(Base):
    """El stock es la suma de movimientos, no un número editable (design D5)."""

    __tablename__ = "stock_movement"
    __table_args__ = (
        CheckConstraint(f"kind IN {STOCK_KINDS}", name="kind"),
        CheckConstraint("kind = 'ajuste' OR quantity >= 0", name="quantity"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    medication_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medication.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    quantity: Mapped[float] = mapped_column(Numeric(10, 2))
    dose_id: Mapped[str | None] = mapped_column(ForeignKey("dose.id", ondelete="SET NULL"), unique=True)
    note: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()


PRESCRIPTION_KINDS = ("simple", "retenida", "cheque", "otra")
PICKUP_PLACES = ("cesfam", "hospital", "farmacia_comunal", "farmacia_privada", "punto_retiro", "despacho")
PICKUP_STATUSES = ("programado", "completo", "parcial", "sin_stock", "no_realizado")


class Prescription(Base):
    __tablename__ = "prescription"
    __table_args__ = (
        CheckConstraint(f"kind IN {PRESCRIPTION_KINDS}", name="kind"),
        CheckConstraint("deliveries > 0", name="deliveries"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(Text, server_default="simple")
    issued_on: Mapped[date] = mapped_column(Date)
    expires_on: Mapped[date] = mapped_column(Date)
    center_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("health_center.id", ondelete="SET NULL"))
    deliveries: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    notes: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = version_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = created_at()


class PrescriptionItem(Base):
    __tablename__ = "prescription_item"

    prescription_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("prescription.id", ondelete="CASCADE"), primary_key=True)
    medication_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medication.id", ondelete="CASCADE"), primary_key=True)
    quantity_per_delivery: Mapped[float] = mapped_column(Numeric(10, 2))


class Pickup(Base):
    __tablename__ = "pickup"
    __table_args__ = (
        CheckConstraint(f"place IN {PICKUP_PLACES}", name="place"),
        CheckConstraint(f"status IN {PICKUP_STATUSES}", name="status"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    prescription_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("prescription.id", ondelete="CASCADE"), index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    scheduled_on: Mapped[date] = mapped_column(Date, index=True)
    time_window: Mapped[str | None] = mapped_column(Text)
    place: Mapped[str] = mapped_column(Text)
    center_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("health_center.id", ondelete="SET NULL"))
    responsible_account_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("account.id", ondelete="SET NULL"), index=True)
    to_bring: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="programado")
    follow_up_on: Mapped[date | None] = mapped_column(Date)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = created_at()


class PickupItem(Base):
    __tablename__ = "pickup_item"

    pickup_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pickup.id", ondelete="CASCADE"), primary_key=True)
    medication_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medication.id", ondelete="CASCADE"), primary_key=True)
    expected: Mapped[float] = mapped_column(Numeric(10, 2))
    received: Mapped[float | None] = mapped_column(Numeric(10, 2))
    stock_movement_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("stock_movement.id", ondelete="SET NULL"))


CONTACT_KINDS = ("orientacion", "reclamo", "urgencia", "otro")


class ContactChannel(Base):
    """Teléfonos y canales de orientación o reclamo. Editable; cada dato lleva su fuente y fecha de revisión."""

    __tablename__ = "contact_channel"
    __table_args__ = (CheckConstraint(f"kind IN {CONTACT_KINDS}", name="kind"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(Text)
    reviewed_on: Mapped[date] = mapped_column(Date)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


OUTBOX_STATUSES = ("pendiente", "enviado", "fallido", "sin_dispositivo")


class NotificationOutbox(Base):
    """Push pendiente de enviar. El mensaje externo es siempre genérico: el detalle se lee en la app (design D1)."""

    __tablename__ = "notification_outbox"
    __table_args__ = (
        UniqueConstraint("account_id", "unique_key"),
        CheckConstraint(f"status IN {OUTBOX_STATUSES}", name="status"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    unique_key: Mapped[str] = mapped_column(Text)
    critical: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    status: Mapped[str] = mapped_column(Text, server_default="pendiente", index=True)
    attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()


class IdempotencyKey(Base):
    """Respuesta guardada de una escritura con `Idempotency-Key`: un reenvío recibe la misma respuesta
    sin repetir el cambio (spec offline-sync). `status_code` vacío: la primera solicitud sigue en curso."""

    __tablename__ = "idempotency_key"

    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("device.id", ondelete="CASCADE"), primary_key=True)
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    method: Mapped[str] = mapped_column(Text)
    path: Mapped[str] = mapped_column(Text)
    status_code: Mapped[int | None] = mapped_column(Integer)
    content_type: Mapped[str | None] = mapped_column(Text)
    body: Mapped[bytes | None] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


BLOOD_TYPES = ("O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-")
EMERGENCY_FIELDS = ("edad", "prevision", "grupo_sanguineo", "alergias", "condiciones", "medicamentos", "dispositivos")


class EmergencyCard(Base):
    """Ficha de emergencia. Un campo vacío significa "sin información", nunca "no tiene" (spec emergency-card)."""

    __tablename__ = "emergency_card"
    __table_args__ = (CheckConstraint(f"blood_type IS NULL OR blood_type IN {BLOOD_TYPES}", name="blood_type"),)

    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), primary_key=True)
    blood_type: Mapped[str | None] = mapped_column(Text)
    allergies: Mapped[str | None] = mapped_column(Text)
    conditions: Mapped[str | None] = mapped_column(Text)
    implanted_devices: Mapped[str | None] = mapped_column(Text)
    contacts: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    lock_screen: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    lock_screen_fields: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    version: Mapped[int] = version_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


DOCUMENT_KINDS = ("receta", "orden", "interconsulta", "resultado", "informe", "epicrisis", "bono", "licencia",
                  "constancia_ges", "consentimiento", "vacuna", "otro")
DOCUMENT_LINKS = ("atencion", "receta", "caso_ges")


class Document(Base):
    """Metadatos de un documento. Los archivos van cifrados en disco con nombre aleatorio (design D1)."""

    __tablename__ = "document"
    __table_args__ = (CheckConstraint(f"kind IN {DOCUMENT_KINDS}", name="kind"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    document_date: Mapped[date | None] = mapped_column(Date, index=True)
    center_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("health_center.id", ondelete="SET NULL"))
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    size_bytes: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int] = mapped_column(Integer)
    extracted_text: Mapped[str | None] = mapped_column(Text)
    ocr_status: Mapped[str] = mapped_column(Text, server_default="pendiente")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    version: Mapped[int] = version_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = created_at()


class DocumentPage(Base):
    __tablename__ = "document_page"

    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document.id", ondelete="CASCADE"), primary_key=True)
    number: Mapped[int] = mapped_column(Integer, primary_key=True)
    mime: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(Text)
    storage_name: Mapped[str] = mapped_column(Text, unique=True)


class DocumentLink(Base):
    __tablename__ = "document_link"
    __table_args__ = (CheckConstraint(f"target_kind IN {DOCUMENT_LINKS}", name="target_kind"),)

    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document.id", ondelete="CASCADE"), primary_key=True)
    target_kind: Mapped[str] = mapped_column(Text, primary_key=True)
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)


GES_CASE_STATUSES = ("activo", "cerrado")
GES_STAGE_KINDS = ("sospecha", "confirmacion", "diagnostico", "tratamiento", "seguimiento", "otra")


class GesCatalogVersion(Base):
    __tablename__ = "ges_catalog_version"

    version: Mapped[str] = mapped_column(Text, primary_key=True)
    decree: Mapped[str] = mapped_column(Text)
    valid_from: Mapped[date] = mapped_column(Date)
    source: Mapped[str] = mapped_column(Text)
    verified_on: Mapped[date] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    loaded_at: Mapped[datetime] = created_at()


class GesProblem(Base):
    """Problema de salud del catálogo oficial: número, nombre y enlace. Sin plazos: no se infieren (design D3)."""

    __tablename__ = "ges_problem"

    version: Mapped[str] = mapped_column(ForeignKey("ges_catalog_version.version", ondelete="CASCADE"), primary_key=True)
    number: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    link: Mapped[str] = mapped_column(Text)


class GesCase(Base):
    __tablename__ = "ges_case"
    __table_args__ = (
        CheckConstraint(f"status IN {GES_CASE_STATUSES}", name="status"),
        ForeignKeyConstraint(["catalog_version", "problem_number"], ["ges_problem.version", "ges_problem.number"],
                             name="fk_ges_case_problem"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    catalog_version: Mapped[str] = mapped_column(Text)
    problem_number: Mapped[int] = mapped_column(Integer)
    notified_on: Mapped[date | None] = mapped_column(Date)
    insurer: Mapped[str | None] = mapped_column(Text)
    provider: Mapped[str | None] = mapped_column(Text)
    started_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text, server_default="activo")
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("account.id", ondelete="SET NULL"))
    version: Mapped[int] = version_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = created_at()


class GesStage(Base):
    """Etapa de un caso. La fecha límite la ingresa la persona desde su documentación, con su origen."""

    __tablename__ = "ges_stage"
    __table_args__ = (
        CheckConstraint(f"kind IN {GES_STAGE_KINDS}", name="kind"),
        CheckConstraint("deadline IS NULL OR deadline_source IS NOT NULL", name="deadline_source"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ges_case.id", ondelete="CASCADE"), index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("member.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    deadline: Mapped[date | None] = mapped_column(Date, index=True)
    deadline_source: Mapped[str | None] = mapped_column(Text)
    completed_on: Mapped[date | None] = mapped_column(Date)
    version: Mapped[int] = version_column()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class NoticePreference(Base):
    """Preferencias de aviso por cuenta (spec notifications). Sin fila: todo activo y sin horario de silencio."""

    __tablename__ = "notice_preference"

    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"), primary_key=True)
    quiet_start: Mapped[time | None] = mapped_column(Time)
    quiet_end: Mapped[time | None] = mapped_column(Time)
    timezone: Mapped[str] = mapped_column(Text, server_default="America/Santiago")
    critical_in_quiet: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    disabled_kinds: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
