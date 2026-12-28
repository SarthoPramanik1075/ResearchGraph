"""Ask Supabase to visit the live API's health check every 10 minutes.

Render's free plan puts the API to sleep after 15 minutes without visitors, and waking
it takes about a minute. GitHub's scheduled job (.github/workflows/keep-api-awake.yml)
was meant to prevent that, but GitHub ran it only about 4 times a day. Supabase's
scheduler (pg_cron) runs on time, and pg_net lets it send the web request.

This is set up once on Supabase only, not in supabase/migrations: the local test
database doesn't have these extensions. Running it again just updates the jobs.

    LIVE_API_URL=https://<api address> uv run --env-file .env python scripts/keep_awake.py

The address comes from the environment so it stays out of the public repository.
Use --remove to stop the visits.
"""

import os
import sys

import psycopg

PING = "keep-api-awake"
CLEANUP = "keep-api-awake-cleanup"


def main() -> None:
    remove = "--remove" in sys.argv
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=20, autocommit=True) as db:
        if remove:
            for job in (PING, CLEANUP):
                db.execute(
                    "select cron.unschedule(jobname) from cron.job where jobname = %s", [job]
                )
            print("Removed the scheduled visits.")
            return

        url = os.environ["LIVE_API_URL"].rstrip("/") + "/health"
        # The address goes inside the job's SQL text, so allow only a plain https address.
        if not url.startswith("https://") or any(c in url for c in "'\\ ;"):
            sys.exit("LIVE_API_URL must be a plain https:// address.")
        db.execute("create extension if not exists pg_cron with schema pg_catalog")
        db.execute("create extension if not exists pg_net with schema extensions")
        # A request that arrives while the API sleeps still wakes it, so a short timeout
        # is enough; the next visit 10 minutes later finds it awake.
        visit = f"select net.http_get(url := '{url}', timeout_milliseconds := 30000)"
        db.execute("select cron.schedule(%s, %s, %s)", [PING, "*/10 * * * *", visit])
        # The scheduler keeps a row per run; keep one week of them.
        db.execute(
            "select cron.schedule(%s, %s, %s)",
            [
                CLEANUP,
                "30 3 * * *",
                "delete from cron.job_run_details where end_time < now() - interval '7 days'",
            ],
        )
        for row in db.execute(
            "select jobname, schedule, active from cron.job where jobname like 'keep-api-awake%'"
        ):
            print(row)


if __name__ == "__main__":
    main()
