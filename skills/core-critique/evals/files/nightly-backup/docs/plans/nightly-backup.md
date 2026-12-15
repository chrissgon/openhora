# Plan: nightly database backup

Date: 2038-11-25

## What we will do
1. At 02:00 UTC a cron job on the database server runs `pg_dump` of the shop database and compresses it.
2. The dump is copied to a bucket `shop-backups` in the same cloud account and region as the database.
3. A lifecycle rule deletes dumps older than 7 days.
4. If the copy fails, the job writes a line to the server log.

## Why this is enough
The database is 18 GB, so a dump takes about 20 minutes and the copy about 5. One dump a night meets the goal of the brief. The bucket is durable, so we do not need a second copy.

## Rollout
Lena sets up the cron job on 2038-11-30 and checks on 2038-12-01 that a file is in the bucket.
