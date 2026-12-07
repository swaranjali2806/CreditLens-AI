from datetime import date, datetime

from sqlalchemy import (BigInteger, Boolean, Date, DateTime, ForeignKey,
                        Integer, Numeric, String, func)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

BigPK = BigInteger().with_variant(Integer, "sqlite")


class Base(DeclarativeBase):
    pass


class Applicant(Base):
    __tablename__ = "applicants"
    applicant_id: Mapped[int] = mapped_column(BigPK, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(150), index=True)
    dob: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    applications: Mapped[list["Application"]] = relationship(back_populates="applicant")


class Application(Base):
    __tablename__ = "applications"
    application_id: Mapped[int] = mapped_column(BigPK, primary_key=True, autoincrement=True)
    external_ref: Mapped[str] = mapped_column(String(60), unique=True)
    applicant_id: Mapped[int] = mapped_column(ForeignKey("applicants.applicant_id"))
    loan_type: Mapped[str] = mapped_column(String(50), default="PERSONAL")
    requested_amt: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    status: Mapped[str] = mapped_column(String(20), default="RECEIVED")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    applicant: Mapped[Applicant] = relationship(back_populates="applications")
    documents: Mapped[list["Document"]] = relationship(back_populates="application")


class Document(Base):
    __tablename__ = "documents"
    document_id: Mapped[int] = mapped_column(BigPK, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.application_id"))
    doc_type: Mapped[str] = mapped_column(String(20))
    file_path: Mapped[str] = mapped_column(String(500))
    file_hash: Mapped[str] = mapped_column(String(64), index=True)
    is_scanned: Mapped[bool] = mapped_column(Boolean, default=False)
    ocr_quality: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    application: Mapped[Application] = relationship(back_populates="documents")
    fields: Mapped[list["ExtractedField"]] = relationship(back_populates="document")


class ExtractedField(Base):
    __tablename__ = "extracted_fields"
    field_id: Mapped[int] = mapped_column(BigPK, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.document_id"), index=True)
    field_name: Mapped[str] = mapped_column(String(80))
    field_value: Mapped[str | None] = mapped_column(String(500), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3), nullable=True)
    source: Mapped[str] = mapped_column(String(10))  # TEXT / OCR / LLM
    document: Mapped[Document] = relationship(back_populates="fields")
