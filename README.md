# The Daily Quill — Render + Supabase

Local: install requirements, run `python app.py`, open http://127.0.0.1:5000. SQLite and local uploads are used when DATABASE_URL is absent. Default local demo password: Demo1234!.

Online: create a fresh Supabase project. In Connect choose Session pooler (IPv4), copy the PostgreSQL URI, replace the password placeholder with your URL-encoded database password. Create a public Storage bucket named `quill-images` (public reads only; no public write policies). In project API keys copy the legacy service_role key, not anon. Keep it server-side only. Copy the project URL.

Render environment: DATABASE_URL, SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, SECRET_KEY, BPP_DEMO_PASSWORD. Set all before deploying. Build: `pip install -r requirements.txt`. Start: `gunicorn --workers 1 --bind 0.0.0.0:$PORT app:app`. Tables are initialized in quill_private schema; do not expose this schema through the Data API. Images are public by design, including draft images if their URL is known. Old image objects are not automatically deleted. Initial admin/writer/reader accounts share BPP_DEMO_PASSWORD; change each password before public use. Existing SQLite or Neon data is not migrated. Back up database and bucket periodically. Never commit credentials or database files.

Upload app.py, requirements.txt, README.md and templates/page.html to existing GitHub repository; keep other files. Verify registration, login, password change, image upload, and persistence after redeploy. Live cloud testing requires your credentials and is not included.
