---
name: core-lib-migration
description: MANDATORY — load this skill BEFORE you add a migration or alter/create/drop any table, column, index, or constraint in a *-core-lib, and right after changing an entity; do not write it from memory. Creates an Alembic revision under data_layers/data/db/migrations/versions/ with matching upgrade/downgrade and sa.INTEGER. The model class itself is core-lib-entity.
---

# Create a core-lib migration (Alembic)

Migrations live in `<name>_core_lib/data_layers/data/db/migrations/versions/`.

## How Alembic is wired — there is NO `alembic.ini`, anywhere

`Alembic(core_lib_path, cfg)` (`from core_lib.alembic.alembic import Alembic`)
builds the Alembic `Config()` **in memory** from the yaml node
`core_lib.alembic`. The lib exposes it via `install()` / `uninstall()`
staticmethods on the CoreLib. Do **not** create an `alembic.ini` and do not
invoke the `alembic` CLI with `-c` (§11.1).

## While the lib is UNRELEASED there is exactly ONE migration

Every schema change during initial development is **folded back into**
`<date>_1_create_db.py` — you do not stack revisions. Only after release do new
revisions get added (§11.2).

## After release: ONE migration per change (operator)

One change (one ticket) adds exactly one migration file per lib, holding all of
it (tables, columns, data backfills): numbered the default branch's head + 1 and
dated the latest. A merge that brings another migration with that number means
you renumber yours to the new head + 1 (filename, `revision`, `down_revision`,
`.migration_ver`).

## A value an outside service also holds

A migration reaches only the database. When the value it rewrites also lives
outside it (a payment provider's copy), ship a one-shot job beside it: the host's
script and its own one-time docker compose file, run once after the migration,
every piece opening with `# @DEPRECATED@ remove on <date>` (AGENTS.md §9).

## Naming

- File: `<YYYY-MM-DD>_<N>_<reason_slug>.py` — e.g. `2026-06-21_1_create_db.py`.
- `revision` is a bare integer **as a string** (`'1'`, `'2'`, …); `down_revision`
  is the previous number, or `None` for the first. **Never uuid-style ids.**
- Keep `.migration_ver` (in the migrations dir) in sync — it holds the latest
  revision number as plain text. `Alembic.create_migration(name)` maintains it;
  if you hand-write a migration, update it yourself.

## Canonical shape — everything referenced THROUGH the entities

```python
"""create_db

Revision ID: 1
Revises:
Create Date: 2026-06-21 08:26:06.852789

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import ForeignKey

from foo_core_lib.data_layers.data.db.entities.thing import Thing

revision = '1'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        Thing.__tablename__,
        sa.Column(Thing.id.key, sa.Integer, primary_key=True, nullable=False),
        sa.Column(Thing.workspace_id.key, sa.Integer, ForeignKey('workspace.id'), nullable=False),
        sa.Column(Thing.name.key, sa.VARCHAR(length=255), nullable=False),
    )
    op.create_index(Thing.INDEX_WORKSPACE_ID, Thing.__tablename__, [Thing.workspace_id.key])


def downgrade():
    op.drop_table(Thing.__tablename__)
```

## Rules to enforce (§11)

- **Reference the entity, not literals** — `Thing.__tablename__`,
  `Thing.id.key`, and the entity's `INDEX_*` class constants. The
  index name then exists in exactly one place (entity + migration agree).
- **A name the entity no longer has is written directly where it is used**
  (operator): `op.rename_table('user_comment', Comment.__tablename__)`. No
  `PREVIOUS_TABLE = 'user_comment'` constants at the top of the migration.
- **Every index and constraint name is at most 63 characters** — Postgres
  refuses a longer one (`IdentifierError`), while SQLite takes it, so a SQLite
  test misses it: also compile each table and index with
  `postgresql.dialect()`. Shorten the column list inside the name.
- **An enum value is `Member.value`, never a bare number (operator)** —
  `LicensePlan.UNA_START.value` in a default, a `WHERE` or a backfill. Only a
  number that is no member stays a named constant: a data migration's shift.
- A unique key is `op.create_index(Thing.INDEX_X, Thing.__tablename__, [...],
  unique=True)`, never `sa.UniqueConstraint` (see `core-lib-entity`).
- **No `alembic.ini`; no `alembic -c` CLI invocation** — go through the lib's
  `install()` / `uninstall()`.
- **One migration while unreleased** — fold changes into `_1_create_db.py`.
- `revision` / `down_revision` are stringified integers; update `.migration_ver`.
- **A column nothing reads any more stays (operator)** — drop one only when the
  operator asks for the drop.
- Every `upgrade()` has a matching `downgrade()`.
- **A data rewrite handles only the data that exists when it runs (operator).** It runs before the release that
  needs it, so no branch or guard for values that release introduces (a part no stored row can hold yet).
- Never commit `.coverage` or build artifacts alongside the migration.
- **Written for Postgres only (operator)** — the only production database: plain
  `op.alter_column` / `op.drop_column` / `op.add_column`, never
  `op.batch_alter_table` or anything else only SQLite needs.
- **Test it on a SQLite FILE, never `:memory:`** — Alembic opens its own engine.
  `build_url` strips a leading `/`, so pass `os.path.relpath(path)`; compare the
  migrated schema with `create_all` on a second file. Once a migration alters a
  column (SQLite can't without batch mode), the test runs on the Postgres
  container instead, env-guarded through `run_tests.sh` (§13.5).
- **`MANIFEST.in` ships the migration templates** —
  `recursive-include foo_core_lib/data_layers/data/db/migrations *.mako .migration_ver`,
  or an installed wheel cannot run `install()` (§14).

Create or change the entity first with the `core-lib-entity` skill.
