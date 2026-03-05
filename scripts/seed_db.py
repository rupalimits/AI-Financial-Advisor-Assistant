#!/usr/bin/env python3
"""
Seed database with demo users and ingest sample documents.
Run once after `docker compose up`:
  python scripts/seed_db.py
"""

import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from app.config import settings
from app.core.database import init_db, AsyncSessionLocal
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.models.document import Document, DocumentType
from app.ingestion.pipeline import run_ingestion_pipeline
from sqlalchemy import select

DEMO_USERS = [
    {"email": "admin@ragfinance.com", "password": "Admin123!", "full_name": "Admin User", "role": UserRole.ADMIN},
    {"email": "advisor@ragfinance.com", "password": "Advisor123!", "full_name": "Jane Advisor", "role": UserRole.ADVISOR},
]

SAMPLE_DATA_DIR = Path(__file__).parent.parent / "data" / "synthetic"


async def seed():
    print("🌱 Seeding database...")
    await init_db()

    async with AsyncSessionLocal() as db:
        # ── Create demo users ──────────────────────────────────────────────────
        advisor_user = None
        for user_data in DEMO_USERS:
            result = await db.execute(select(User).where(User.email == user_data["email"]))
            existing = result.scalar_one_or_none()
            if not existing:
                user = User(
                    email=user_data["email"],
                    hashed_password=hash_password(user_data["password"]),
                    full_name=user_data["full_name"],
                    role=user_data["role"],
                )
                db.add(user)
                await db.commit()
                await db.refresh(user)
                print(f"  ✅ Created user: {user.email} ({user.role.value})")
                if user.role == UserRole.ADVISOR:
                    advisor_user = user
            else:
                print(f"  ℹ️  User already exists: {user_data['email']}")
                if existing.role == UserRole.ADVISOR:
                    advisor_user = existing

        # ── Ingest sample portfolio documents ─────────────────────────────────
        if advisor_user and SAMPLE_DATA_DIR.exists():
            txt_files = list(SAMPLE_DATA_DIR.glob("*.txt"))[:5]  # Ingest first 5 for speed
            print(f"\n📄 Ingesting {len(txt_files)} sample documents...")

            for file_path in txt_files:
                # Check if already ingested
                result = await db.execute(
                    select(Document).where(
                        Document.owner_id == advisor_user.id,
                        Document.original_filename == file_path.name,
                    )
                )
                if result.scalar_one_or_none():
                    print(f"  ℹ️  Already ingested: {file_path.name}")
                    continue

                doc = Document(
                    owner_id=advisor_user.id,
                    filename=file_path.name,
                    original_filename=file_path.name,
                    file_path=str(file_path),
                    file_size_bytes=file_path.stat().st_size,
                    mime_type="text/plain",
                    document_type=DocumentType.PORTFOLIO,
                    client_name=_extract_client_name(file_path.name),
                )
                db.add(doc)
                await db.commit()
                await db.refresh(doc)

                try:
                    result = await run_ingestion_pipeline(doc.id, db)
                    print(f"  ✅ {file_path.name} → {result['total_chunks']} chunks")
                except Exception as e:
                    print(f"  ❌ {file_path.name}: {e}")
        else:
            print("\n⚠️  No synthetic data found. Run: python scripts/generate_synthetic_data.py first")

    print("\n✅ Seed complete!")
    print("\n🔑 Demo credentials:")
    for u in DEMO_USERS:
        print(f"   {u['email']} / {u['password']} ({u['role'].value})")


def _extract_client_name(filename: str) -> str:
    """Extract client name from filename like portfolio_CLI-0001_John_Doe.txt"""
    parts = filename.replace(".txt", "").split("_")
    if len(parts) >= 3:
        return " ".join(parts[2:]).replace("_", " ")
    return filename


if __name__ == "__main__":
    asyncio.run(seed())

