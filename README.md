# School_mng_sys

## Local setup

1. Create a virtual environment and install dependencies:
   `pip install -r requirements.txt`
2. Copy `.env.example` to `.env.local`.
3. Set `SECRET_KEY` and `DATABASE_URL`.
4. Run `python manage.py migrate`.
5. Start the application with `python manage.py runserver`.

If `DATABASE_URL` is omitted locally, Django uses `db.sqlite3`.

## Vercel

The Vercel project is configured for Django and installs `requirements.txt`.
Configure these variables in Vercel:

- `SECRET_KEY`: a long random value
- `DATABASE_URL`: the PostgreSQL connection string
- `DEBUG`: `False`
- `ALLOWED_HOSTS_EXTRA`: optional comma-separated custom domains

Vercel deployments require `SECRET_KEY` and `DATABASE_URL`.