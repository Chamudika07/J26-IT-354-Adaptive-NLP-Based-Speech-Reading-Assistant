from sqlalchemy import DateTime, Uuid
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import DeclarativeBase

from app.db.base import TimestampMixin, UUIDPrimaryKeyMixin
from app.db.model_registry import target_metadata


def test_mixins_use_postgresql_uuid_and_timezone_aware_timestamps() -> None:
    class IsolatedBase(DeclarativeBase):
        pass

    class SyntheticRecord(UUIDPrimaryKeyMixin, TimestampMixin, IsolatedBase):
        __tablename__ = "synthetic_test_record"

    columns = SyntheticRecord.__table__.columns
    assert isinstance(columns.id.type, Uuid)
    assert columns.id.type.compile(dialect=postgresql.dialect()) == "UUID"
    assert columns.id.primary_key
    for name in ("created_at", "updated_at"):
        assert isinstance(columns[name].type, DateTime)
        assert columns[name].type.timezone
        assert not columns[name].nullable


def test_registered_foundation_tables_only() -> None:
    assert set(target_metadata.tables) == {
        "reading_assessment_materials",
        "reading_materials",
        "reading_material_revisions",
        "reading_material_processing_runs",
        "reading_material_sentence_features",
        "reading_material_sources",
        "reading_material_extraction_runs",
        "reading_material_extraction_pages",
        "reading_assessment_sessions",
        "reading_assessment_results",
        "users",
        "auth_sessions",
        "auth_refresh_tokens",
        "roles",
        "user_roles",
        "learner_profiles",
        "guardian_learner_relationships",
        "educator_learner_relationships",
        "learner_preferences",
        "consent_notice_versions",
        "consent_records",
        "oral_reading_sessions",
        "oral_reading_attempts",
        "learner_difficult_words",
    }
    for table in target_metadata.tables.values():
        assert list(table.primary_key.columns.keys()) == ["id"]
        assert isinstance(table.c.id.type, Uuid)
        for column in table.columns:
            if isinstance(column.type, DateTime):
                assert column.type.timezone
        assert all(constraint.name for constraint in table.constraints)
