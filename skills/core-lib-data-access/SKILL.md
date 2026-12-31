---
name: core-lib-data-access
description: MANDATORY — load this skill BEFORE you add or change a DataAccess, DAO, repository, query class, or any get_by/list/filter lookup for a *-core-lib entity; do not write it from memory. Creates pure-CRUD DataAccess on CRUDDataAccess / CRUDSoftDeleteDataAccess / CRUDSoftDeleteWithTokenDataAccess with an optional RuleValidator. Business logic and caching go in core-lib-service.
---

# Create a core-lib DataAccess (query layer)

> **Keep it super simple.** Plain code, one class with one meaning, names and types that say what a thing is: [`AGENTS.md`](../../AGENTS.md) "Writing core-lib code — keep it super simple". Re-read your change against it before handing over.
>
> **Never a class that stores itself.** A class never keeps, looks up or reaches into instances of itself (no class-level dict of its own instances, no static "current one" lookup, no reading another instance's `_private` fields). Split it: a dataclass for the data, a `Registry` for the store, a logic class for the work (AGENTS.md, "One class, one meaning").

A DataAccess is **pure CRUD** over a single entity: insert one row, fetch one
row, update one by PK, soft-delete one by PK, list by simple filters. No
business logic, no reconciliation, no cross-row decisions, no scoping — those
belong in the Service.

## ⛔ No guards. `grep -n "raise ValueError\|raise_if_" ` must return nothing.

"No business logic" includes **every `if` that raises**. An argument guard is a
judgement about the operation, and the operation belongs to a Service. A domain
rule belongs in `validate()`. What is left for this layer is the
`RuleValidator`.

```python
# WRONG — three kinds of logic that do not belong in this layer
def create(self, assessment_id: int, data: dict = None):
    raise_if_not_positive_int('assessment_id', assessment_id)  # argument guard
    payload = dict(data or {})
    payload[Thing.assessment_id.key] = assessment_id
    if not (payload.get('form_page_field_id') or payload.get('custom_field_id')):
        raise ValueError('needs one of them')                 # DOMAIN rule
    return super().create(payload)
```

There is no "right" version of that method — see below. Delete it.

| what it is | where it goes |
|---|---|
| `raise_if_not_positive_int('x', x)` — an argument guard | the **Service** method that owns the operation |
| a domain rule (`must name one of A or B`) | **`validate()`**, at publish time |
| "must be an int / max length / a rule no column type carries" | this file's **`RuleValidator`** |
| "may not be null / must be present" | the **column** — `nullable=False` |

## ⛔ Never override `create`. `grep -n "def create" ` must return nothing.

`CRUD.create(data: dict)` already validates through the `rule_validator` you
passed to `__init__`, then inserts. An override can only do three things, and
all three are wrong:

```python
# ⛔ REJECTED
def create(self, workspace_id: int, name: str):
    if not workspace_id:                                     # (1) business logic
        raise ValueError('create requires workspace_id')
    return super().create(create_rule_validator.validate_dict({  # (2) a 2nd validator
        Thing.workspace_id.key: workspace_id,                # (3) repacking args into
        Thing.name.key: name,                                #     the dict base takes
    }))
```

1. **Guarding arguments is business logic** — the Service's, per the section above.
2. **A second `RuleValidator` has nowhere to run.** `CRUD` takes exactly one, in
   `__init__`, and uses it on both write paths. A `create_rule_validator` can
   only fire from inside an override, so it exists purely to justify the
   override's existence.
3. **Repacking positional args into a dict buys nothing** — `create(data: dict)`
   already took a dict. It only guarantees every call site breaks when a column
   is added.

The Service passes the whole payload:

```python
thing = self._thing_da.create({
    Thing.workspace_id.key: workspace_id,
    Thing.name.key: name,
})
```

**And don't restate the schema in the allow-list.**
`ValueRuleValidator(Thing.workspace_id.key, int, nullable=False)` next to
`Column(INTEGER, nullable=False)` is one fact in two files that drift. The
database enforces presence, nullability and length itself — a null identity
column raises `IntegrityError` at flush, under sqlite as well as Postgres.
Declare only what the schema **cannot** say: a Python type a permissive DB
would coerce, or a `custom_validator` for a rule no column type carries.

**One list, two paths — and they behave differently:**

```
update(id, data)  -> validate_dict(data)                     strict:     unknown key raises
create(data)      -> validate_dict(data, strict_mode=False)  NOT strict: unknown key passes
```

So on an append-only table, an allow-list left EMPTY to mean "nothing may ever
be updated" also means **create checks nothing at all** — on the one path that
table actually uses. Write the columns into the single list. Immutability is
then a property of the service surface (no service method issues that update),
asserted by a test over the public API — never by overriding `update` to raise,
which is business logic in a DataAccess again.

**Read methods take what they are given.** Without a guard, a `None` parent
compiles to `IS NULL` and returns an empty list — never another tenant's rows.
The Service already guarded; a second check here is a copy of a decision made
one layer up, and two copies can disagree.

**A query never changes the data it reads (operator):** no joining, formatting or converting in
SQL; the caller gives the value in its stored shape. See "A DataAccess holds NO business logic" in
`AGENTS.md`.

## ⛔ Never commit, never flush. `grep -n "\.commit()\|\.flush()"` must return nothing.

`SqlAlchemyConnection` does both when the `with self._db.get() as session:` block
exits — commit, flush, close; rollback on an exception — and its sessions use
`expire_on_commit=False`, so the entity a write returns still carries its
generated id afterwards. Inside the Service's `@Transaction()` the same block
only flushes — the id is set when `create` returns — and the commit waits for the
transaction; the DataAccess code is identical either way. A DataAccess only adds
rows and sets attributes.

If the Service needs the stored row — its id, a value the database filled in —
it reads it back through its own cached `get` after the write. Never flush early
to get it.

## Steps

1. Confirm the entity exists (use `core-lib-entity` first if not).
2. Choose a base class by the entity's delete strategy (table below).
3. Create `data_layers/data_access/<entity>_data_access.py`.
4. Add a `RuleValidator` if writes need field validation/coercion.
5. Add only thin query methods (`get_by_*`, `all`, simple filters). Anything
   smarter is a Service concern.

## Base classes

| Base | Delete | Required mixins | Use when |
|---|---|---|---|
| `CRUD` | abstract | — | custom get/delete logic |
| `CRUDDataAccess` | hard | — | plain CRUD, hard deletes |
| `CRUDSoftDeleteDataAccess` | soft | `SoftDeleteMixin` | `get()` filters `deleted_at IS NULL`; `delete()` sets it |
| `CRUDSoftDeleteWithTokenDataAccess` | soft | both mixins | same + indexed `deleted_at_token` lookup |

The token is the deletion's epoch second: a key soft-deleted twice in one second collides on its unique index. A
list save adds the new keys, soft-deletes the left-out ones and updates the kept ones; never delete all, then insert.

Constructor for all CRUD variants:
`__init__(self, db_entity, db: SqlAlchemyConnectionFactory, rule_validator: RuleValidator = None)`.

## Canonical template (copy this shape — §5)

```python
from core_lib.connection.sql_alchemy_connection_factory import SqlAlchemyConnectionFactory
from core_lib.data_layers.data_access.db.crud.crud import CRUD
from core_lib.data_layers.data_access.db.crud.crud_soft_data_access import CRUDSoftDeleteDataAccess
from core_lib.rule_validator.rule_validator import RuleValidator, ValueRuleValidator

from foo_core_lib.data_layers.data.db.entities.thing import Thing

allowed_update_types = [                       # the ONE allow-list, both paths
    ValueRuleValidator(Thing.workspace_id.key, int),
    ValueRuleValidator(
        Thing.name.key,
        str,
        custom_validator=lambda v: bool(v) and len(v) <= 255,
    ),
]
rule_validator = RuleValidator(allowed_update_types)


class ThingDataAccess(CRUDSoftDeleteDataAccess):

    def __init__(self, db: SqlAlchemyConnectionFactory):
        CRUD.__init__(self, Thing, db, rule_validator)      # CRUD.__init__, not the subclass
```

That is the whole class — no `create`, no guards, domain queries only.

## Rules to enforce (from AGENTS.md)

- **A DataAccess knows only its own domain** (operator rule). A plain table's DA
  (a group and its memberships) never filters by or joins for a feature built on
  it (a sharing flag, who receives a share). Those queries go in the feature's DA,
  which knows both and may join the plain tables; its Service owns them and their
  cache. Check before writing a query: does every condition belong to this DA's
  domain? If one belongs to a feature on top, the query belongs to that feature.

- **Extends `DataAccess`** — every class in this folder, including shared bases
  and mixins. A shared reader written as a bare `object` is the only thing in
  `data_access/` not declaring what layer it is in. Put it ALONGSIDE the CRUD
  base rather than replacing it when its users need different CRUD behaviour;
  the MRO linearises with the marker last.

- **MUST subclass a core-lib CRUD base.** Hand-rolled `session.add()` /
  `session.flush()` / bespoke get/update/delete loops are **rejected in
  review** — the base already does the writable-field introspection (§5).
- **`CRUD.__init__(self, Entity, db, rule_validator)`** in `__init__` — not the
  subclass's `__init__` (§5).
- **`rule_validator` is module-level, next to the class** — ONE of them, built
  from an `allowed_update_types` list, one `ValueRuleValidator(Entity.col.key,
  type, custom_validator=...)` per column (§5). Exactly one: `RuleValidator`
  keys its rules by column, so a second rule for a column silently replaces the
  first (a merge that adds the column on both sides keeps the stricter) (§12).
- **Every constant sits at the top of the file**, right after the imports, as
  the allow-list and `rule_validator` do in the template — never between two
  methods ("Constants live at the top of the file" in `AGENTS.md`).
- **Never override `create`** (§5.1). `CRUD.create(data: dict)` plus that
  validator is the write API; the Service passes the whole payload. No second
  `create_rule_validator`, and no allow-list entry restating a column's type or
  `nullable=False`. **`update` overrides strip immutable columns** before
  `super().update(id, data)` (§5).
- **Never returns soft-deleted rows**; don't add `include_deleted` (§5).
- **No query that exists only for a Service pre-check** (a `get_by_<unique
  columns>` read before a create): the unique index refuses the duplicate and
  the Service's `@DuplicateErrorHandler()` answers 409 (§6).
- **A write the service must commit together with another table's, or a
  check-then-write behind a guard, needs nothing here.** The Service puts
  `@Transaction()` on its method and every call to this DataAccess joins that
  one session by itself. The DataAccess stays session-free: no `session`
  parameter, no `transaction()` / `*_in_transaction` / `get_for_update(session, …)`
  methods. A row lock is an ordinary query method (`SET LOCAL lock_timeout`, then
  `session.get(Entity, id, with_for_update=True)`) the Service calls inside its
  transaction (§6). Rows that do not exist yet (a list's order) take a
  transaction advisory lock keyed by the parent id instead
  (`pg_advisory_xact_lock`, a no-op on sqlite). The lib owns it; hosts never see it.
- **Column references are `Entity.col.key` / `Entity.col`** — never string
  literals (§5), and that holds in EVERY position, not just a query: a set,
  tuple, module constant, comparison or argument. In a filter set a stale
  literal fails *silently* — the name stops matching and the column stops
  being excluded (§4.3).
- **An enum column's rule names the enum class as its type**:
  `ValueRuleValidator(Thing.kind.key, Thing.ThingKind)`. `int` with `is_int_enum`
  lets the raw int through, and the `IntEnum` column then fails on it at flush;
  that form needs a `custom_converter` back to the member.
- **Errors:** your own arg guards raise `ValueError`; the base's guards are
  bare `assert` (→ `AssertionError`); a missing row on `get` is
  `StatusCodeException(404)` (§5).
- **What a query returns** — the entity when its caller uses nearly all of it (never narrowed to drop a few unread
  columns); only the columns shown when a list or report query reads many rows nobody has fetched, a shared field set
  composed in (`session.query(Member.id, *MEMBER_SUMMARY_FIELDS)`). Never a query for part of ONE row a cached
  getter already returns: that is a Service method over the getter ("Part of a row" and "A set of an entity's fields
  that several readers use is declared once" in `AGENTS.md`).
- **A query for ids only returns a plain list of ids** (operator): the DataAccess
  ends with `return [row.id for row in result]`, typed `-> list`, and the Service
  returns it as it is, never looping over rows itself (§5).
- **Cross-entity guards** live in module-level helpers inside the DA file (§5).
- **A paged list is two methods over one private query builder:** `page(...,
  start_row, page_size)` (`offset` + `limit`) and `count(...)` (`order_by(None)
  .count()`), each one statement, so the page and its total never filter
  differently. The builder orders by the list's order and then a unique column
  (the id), or a page boundary inside a tie can repeat or skip a row (§5).
- **A count shown without its list is a `count` query over the list's builder**
  (operator), never the list fetched to be measured (§6).
- **A DB DataAccess is only ever called BY a Service** — never from a host app,
  a test, or another lib (§5).

Expose this DataAccess only through a Service — never as a public attribute of
the main CoreLib class. Build the Service next with `core-lib-service`.
