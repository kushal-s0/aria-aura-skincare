# Database Migrations

## Local Development (SQLite)
No manual step is needed. On startup, FastAPI automatically creates all tables in `aria_local.db` using SQLAlchemy `Base.metadata.create_all()`.

## Production (Supabase PostgreSQL — Free Tier)
1. Create a free Supabase project (no credit card required).
2. Open **SQL Editor** in the Supabase dashboard.
3. Paste and run the contents of `001_initial_schema.sql`.
4. Go to **Connect -> Connection String -> Session Pooler** (IPv4-compatible for Render free tier).
5. Copy the URI and format it for SQLAlchemy + psycopg3:
   `postgresql+psycopg://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require`
6. Set `DATABASE_URL` in Render environment variables.
