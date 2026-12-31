# AGENTS Notes — core-lib (canonical rulebook for every `*-core-lib`)

> **This file is the single, canonical rulebook for every `*-core-lib` package
> — present or future.** Read the AGNOSTIC principles first, then follow the
> **canonical recipe** (§0–§17) for building or extending a library. The recipe
> is distilled from the real sibling libs plus every owner correction; its §0
> meta-rule is *never invent* — if the existing libs don't do it, don't do it.
>
> Library-specific lessons stay in that library's own `AGENTS.md`. This file
> references no file outside this library.

---

# Read the rules before every task; no core-lib, stop (operator, strict)

Before any task, whichever repo it changes, an agent reads the task repos' `AGENTS.md` files and the skills in
`skills/`. When this `core-lib` repo is not in the task, it stops and asks the operator for it. What the operator
teaches in a task is added to the `AGENTS.md` or skill that owns it.

---

# Agents write tests; the operator runs them (operator rule)

An agent never runs a test suite, a mutation check, a linter, a server, or anything in the background or in
Docker (`docker compose up`, `moto.server`): a process left running blocks the operator's machine. It writes and
updates the tests, and its done summary says what was not run. Every "run" in this file and in `skills/` is the
operator's step.

---

# Read the rules before any task; no core-lib checkout, no task (operator, strict)

Before every task, in any repository, an agent reads that repository's `AGENTS.md`, this file and `skills/`. When
the task has no `core-lib` checkout, it stops and asks the operator to pull it. What the operator teaches during a
task is written into that repository's `AGENTS.md`, and into this file or the matching skill when it holds for every
library.

---

# Answers come from the code, never a guess (operator rule)

An answer about how the system behaves (what a table holds, who sees a screen, what a request saves) is read in
the code first, and names where. What is not checked yet is said to be unchecked, never stated as fact.

---

# A question gets an answer, not a change (operator rule)

When the operator asks to check, explain or plan something, an agent reads and answers: it edits no file, a rules file
included. It changes code only once the operator says which change to make. While the operator is still sending material
(screenshots, notes) and says to only take it in, an agent replies with a short acknowledgement: it analyzes nothing
until told.

---

# A column name is NEVER a string literal — `Entity.column.key`

One rule, stated once, because it is the single most repeated review
correction. It already appears per-layer in §5, §6, §11.3 and §13; this is the
consolidated form.

**Anywhere you name a column outside the entity's own class body, write
`Entity.column.key`.** Never `'scale_key'`, never `'normalized'`, never
`'project_id'`.

| Where | Correct | Wrong |
|---|---|---|
| Migration column | `sa.Column(Thing.name.key, …)` | `sa.Column('name', …)` |
| Migration table / index | `Thing.__tablename__`, `Thing.INDEX_*` | `'thing'`, `'ix_thing_name'` |
| Query filter | `Thing.workspace_id == x` | `text("workspace_id = …")` |
| DataAccess payload | `{Thing.name.key: value}` | `{'name': value}` |
| `ValueRuleValidator` | `ValueRuleValidator(Thing.name.key, str)` | `ValueRuleValidator('name', str)` |
| Reading a service dict | `row[Thing.name.key]` | `row['name']` |
| **Test assertion** | `self.assertEqual('x', row[Thing.name.key])` | `row['name']` |

**Why.** A service returns plain dicts via `@ResultToDict`, whose keys are the
column names. A literal is a silent copy of a name that lives somewhere else:
rename the column and the literal still parses, still type-checks, and returns
`None` or a `KeyError` at runtime instead of failing at the rename. `.key` makes
the name exist in exactly ONE place, so a rename is caught by the import rather
than by a user.

**The two exceptions**, both because the mapping is not configured yet or the
target is not ours:

1. **Inside the entity's own `__table_args__`** — at class-body time `.key` on a
   just-declared Column is not usable, so `Index('ix…', 'workspace_id')` uses
   literals (§4).
2. **A `ForeignKey` target** — `ForeignKey('workspace.id')` names another
   table's column, which may not be importable (§11.3).

## The same rule for dict payloads you invent — and ONE declaration only

A library also builds dicts that are NOT rows: an observer event payload, a
JSON column's inner shape, a params blob. Those keys are a contract with a
consumer and deserve one home. But **only the keys nothing else already owns.**

A key a client puts in a row's JSON for its own use (the id of a chat message it already shows,
so the echo can replace it) is declared in the same enum as every other key of that JSON, even when
the server never reads it. When a second client needs a behaviour one client already has, it reuses
that client's key and flow, never a new one (operator: the admin's pending message copies mobile's `temp_id`).

### If a name has an owner, use the owner. Do not re-declare it.

The entity IS the declaration, and `Entity.column.key` is how every layer reads
it — queries, migrations, row dicts, test assertions, and payloads. A payload
key that is a column is read the same way, at the call site:

```python
entry = {
    AssessmentScaleScore.normalized.key: score.normalized,   # the entity owns it
    AssessmentSubmission.submitted_at.key: _epoch(submission.submitted_at),
    'assessment_key': assessment.key,      # nothing owns this one -> enum
}
```

**Both of these are wrong, and they fail differently:**

```python
class ScoreKey(str, enum.Enum):
    NORMALIZED = 'normalized'                          # WRONG - a copy that DRIFTS
    NORMALIZED = AssessmentScaleScore.normalized.key   # WRONG - an ALIAS
```

The literal is the classic bug: rename the column and the payload silently
stops matching the table, with every test still green. The alias cannot drift —
which is why it survives review — but it is a **third handle for one string**.
Now three spellings exist and there is no rule saying which to use, so the next
person picks whichever they saw last. Redundancy in a NAME is how a codebase
grows three vocabularies for one concept.

Same for a JSON param a rule reads: if the entity declares
`AssessmentCompareRule.PARAM_CUTOFF = 'cutoff'`, a finding that echoes that
value back reports it under `PARAM_CUTOFF` — not under a `CompareInputKey.CUTOFF`
that merely points at it.

### What an enum in `constants/` is actually for

Only names **no entity owns**, AND only when there are enough of them to be a
SHAPE:

- composed names a payload invents — `a`, `b`, `delta`, `delta_seconds`
- a name qualified to disambiguate a flat payload — a `key` column emitted as
  `assessment_key` because the same dict already carries a `scale_key`

A healthy `constants/core_lib_constants.py` **imports no entity at all.** If it
needs one, the name it is declaring already has a home.

**A ONE-MEMBER enum is not a shape — use a plain module constant.** An enum
documents the shape of a payload; a single string has no shape to document, and
two one-member enums in one module managed to declare the *same* value twice
before anyone noticed.

**Several values of ONE kind are one enum named for that kind, never a run of module constants (operator).** The
values a column stores (an audit row's `component`, `target_type`, a fixed `actor_id`) group as `AuditComponent.X`,
`AuditTargetType.X`, not `AUDIT_EVENT_X = '...'` lines side by side; the code passes the member and reads `.value`
only where the string leaves for storage. Mind the shape rule above: a kind with one value stays a constant.

**An enum that mirrors a METHOD SIGNATURE is not a declaration.** `@Observe`
builds its event value with `get_func_parameters_as_dict`, so the payload's keys
ARE the emitting method's parameter names — rename a parameter and the real key
moves while the enum keeps saying the old one. Worse, nothing outside the
library sees that dict: a listener ABC takes positional arguments, so the enum
documented a contract with nobody. Read it in the single internal unpacker and
say in a comment where the names come from.

**The test to apply to each enum**, in order — if any answer is no, it does not
belong here:

1. Does anything else already own these names (a column, an entity constant)?
2. Does a CONSUMER OUTSIDE the library actually read this dict?
3. Are there enough members that it describes a shape rather than a string?

Mixing in `str` means a member compares, hashes and JSON-encodes as its own
value, so a consumer may read a payload with either the member or the plain
string. Note `str(member)` does **not** — it yields `'PayloadKey.PROJECT_ID'`.
Use the member itself, or `.value`.

For a fixed set of keys inside one entity's JSON column, plain class constants
on that entity (`Entity.PARAM_MATRIX = 'matrix'`) are the right home — the
entity owns its own blob's shape. What is never fine is the same literal at
three call sites.

### A map between two vocabularies is a constant too — declared once

A dict from one enum's members to another vocabulary (a row's status to the
event type it logs, an event type to its title key, one type to the type a
sibling vocabulary uses) is a constant, not a service detail. It lives ONCE, in
the constants module of the vocabulary it maps INTO, beside that enum, named
`<SOURCE>_TO_<TARGET>`:

```python
# constants/event_constants.py, beside EventType, which these maps target
ORDER_STATUS_TO_EVENT_TYPE = {
    Order.OrderStatus.PAID: EventType.ORDER_PAID,
    Order.OrderStatus.REFUNDED: EventType.ORDER_REFUNDED,
}
EVENT_TYPE_TO_TITLE_KEY = {
    EventType.ORDER_PAID: 'event.orderPaid',
    EventType.ORDER_REFUNDED: 'event.orderRefunded',
}
```

Never a private `_STATUS_TYPES = {...}` at the top of a service, a DataAccess or
a host module. The maps over one vocabulary depend on each other (a status
mapped to an event type that has no title fails only at runtime, and is visible
only when the two sit side by side), and a second reader imports the same
object instead of growing its own copy. "Which event does status X write?" then
has one file to open.

- It may import the entity whose nested enum it keys on (§4 nests enums in
  their entity). The "imports no entity" rule above is about re-declared payload
  NAMES, not about maps. If that entity imports the constants module back, give
  the maps their own `constants/<topic>_constants.py`.
- A host that needs a library's map imports it from the library, never
  redeclares it. A map onto a host-owned enum is the host's, in its own
  constants.
- Key it the way its readers look up: by member, or by `.value` when a query
  compares stored ints. Say which in its comment.

### A set of an entity's fields that several readers use is declared once

When more than one reader takes the same columns of an entity (who a record is shown as, the fields every summary of
it carries), the set is ONE constant in the library that owns the entity, written as the columns themselves, next to
its other field sets (or in its constants module, as for maps):

```python
MEMBER_SUMMARY_FIELDS = (Member.first_name, Member.last_name, Member.email)
```

One row is cut to it by ONE method on the entity's Service, which every reader calls, host included ("Part of a row"
below); a query over many rows selects it (`session.query(Member.id, *MEMBER_SUMMARY_FIELDS)`). Never a private
`_KEYS` tuple per service, and never a host re-typing it: the host imports the constant or calls the method. A reader
that needs more composes it (`[*MEMBER_SUMMARY_FIELDS, Member.status]`) rather than re-listing it. Before declaring a
set, grep the libraries for its columns: the copies usually exist already, under other names.

### Enforce it, do not just document it

A rename cannot catch an alias, and neither can any behavioural test — by
runtime a literal, an alias and the column are the same string. It has to be
checked in the SOURCE. Every core-lib should carry the equivalent of
`tests/test_constants_contract.py`: parse `constants/`, and fail if any enum
member is either a literal matching a known column/param name, or an expression
derived from an entity.

---

# Constants live at the top of the file — every kind of file (operator rule)

A file declares its constants at its top, right after the imports: a module's names, keys, maps, field sets, tuning
values and cache-key templates, a DataAccess's allow-list and `rule_validator`, a test's fixture ids, a JS module's
constants. A class's own constants open its body, as an entity's `INDEX_*` names and nested enum do (§4) and as a Java
class's `static final` fields do. Never between two functions, and never beside the one function that reads it.
Constants that belong together sit together (a filter key beside the field it maps to), and the comment that explains
a constant moves up with it. A literal written in more than one place (a route rule several routes share) is one
constant that each of them reads; a route rule only one route uses stays a literal on that route (operator).

---

# Writing core-lib code — keep it super simple (operator rule, every `*-core-lib`)

core-lib's code is short, plain and naive, and that is what makes it good. Code in core-lib and in every library built
on it reads like the code around it, so a reader understands it at once. Before handing over, re-read the change and
cut whatever this list forbids.

**Plain code**

- **Short methods, `if`s and loops, one case per line:** an `if` that returns for each case, never one boolean
  expression packing several. `SqlAlchemyConnectionFactory.identity()` reads "the URL without its password; an
  in-memory sqlite adds its engine", one line each.
- **No indirection a reader has to hunt for:** no metaprogramming (`__init_subclass__`, wrapping a subclass's methods
  when its class is defined), no wrapper class around an object that can carry the behaviour itself, and no function
  passed in as a parameter where the callee can call a method you find by name (`connection_factory.create_connection()`,
  never a `create` callback).
- **Never build an object only to throw it away:** look it up first, build it only when it is missing.
- **Use core-lib's own building blocks before a new mechanism:** a `Registry` holding a dict keyed by thread id, not a
  `ContextVar` with tokens and a thread check.
- **Wrong data from a caller fails; nothing "protects" it by changing it (operator).** A value core-lib or a
  backend cannot take exactly as given (a malformed argument, a cache key memcached refuses, an `expire` of a part
  of a second, a type the cache cannot hold) raises: a `ValueError` naming the value, or the backend's own error.
  It is never rewritten, rounded, cut, hashed, clamped or replaced by a default to make it fit. A protection that
  changes the value changes the caller's behaviour without telling them: a changed key merges two keys, so a
  caller gets another call's result; a changed time silently changes a business rule. Only an encoding that keeps
  the exact meaning is allowed (memcached's absolute Unix time for an expire over 30 days). Every such limit is
  written in the docs, so the caller can send a value that fits.
- **Every implementation of one interface behaves the same, and keeps its backend's advantages (operator).** The
  cache handlers, the connection factories, the clients: wrong data and failures are handled alike on each (a
  failed store raises and leaves the older value; nothing is silently changed). A backend
  whose library fails silently (python-memcached answers `0` for a store it refused) is made to raise, like the
  others. But no implementation is cut down to another's limits: each refuses only what ITS backend cannot keep
  (memcached's 250-byte keys stay memcached's; Redis keeps any key and millisecond expires; RAM keeps any object,
  no JSON). A limit is never made a parameter or a shared rule for backends that do not have it.
- **core-lib reports a backend's failure; it never handles it for the caller (operator).** No catch-and-delete, no
  fallback to "uncached", no retry, no default value: whether a failed cache, a refused value or a down server
  fails the request or is worked around is the decision of whoever uses core-lib, not of core-lib. When a
  behaviour choice reaches the caller (fail or fall back, which error, which default), ask the operator; do not
  choose.
- **No guard or error handling the rest of core-lib lacks** (refusing async functions at decoration): do what
  core-lib already does in the same situation. Collecting errors is right only where the steps are independent and
  the work is already done: after the commit every callback runs, and the first error is raised once all ran
  (`TransactionManager._run_on_commit`), so one failing cache delete never leaves the next keys stale.
- **A check on a stored value reads what it means, never one spelling of it (operator):** trim and lower-case a
  string before comparing it, and parse a structured value (a colour, a date) before comparing its parts. A
  comparison against one spelling silently misses the others (`'#FFFFFF'`, `'#fff'`, `' White '`).

**One class, one meaning (separation of concerns)**

- **Each class does one job, and its name says which**: a connection connects, a decorator starts and ends.
- **A class never stores, finds or reaches into instances of itself. This pattern does not come back, anywhere.** It is
  weird to read and complicated to follow: the reader cannot tell which instance a line works on, or who owns the
  data. Split it into three classes, each with one job:
  1. **the data**: a dataclass holding the values, with no logic;
  2. **the store**: a `Registry` that keeps instances and finds the right one;
  3. **the logic**: a class that takes the data (or asks the store for it) and does the work.

  The tells, each a rejection in review: a class attribute or module-level dict holding instances of the same class; a
  `@staticmethod` / `@classmethod` that looks up "the current one" of its own class; a method reading another
  instance's `_private` fields. In this repo: `TransactionScope` is the data, `TransactionScopeRegistry` the store,
  `TransactionManager` the logic (the scope once held all three).
- **A feature lives in the classes that use it**, never in a base that every subclass inherits "in case".
- **A feature other code may implement gets its own abstract class beside the base**
  (`TransactionalConnectionFactory(ConnectionFactory)`, `TransactionalConnection(Connection)`). The abstract class
  implements the shared flow (`get()`, `__exit__`); a subclass writes only small abstract methods (`create_connection`,
  `flush`, `end`); the plain base stays untouched. A library is a clear interface: an abstract method a subclass cannot
  forget, never a flag or a duck-typed method it has to know about.
- **Existing names and signatures stay** across every subclass: `get()` stays `get()`, and a method added beside it
  names what it does (§1).

**Names and types say what a thing is**

- **Name a value after what it is:** `transaction_scope`, `connection_factory`, never `transaction`, `factory` or
  `create` for something more specific.
- **Every parameter and return value has a type hint, and every hint is a real, imported type** — never
  `typing.TYPE_CHECKING`, never a quoted name the module does not import. The code stays resilient to reflection:
  `typing.get_type_hints()` resolves every hint, where a `TYPE_CHECKING` name raises `NameError`. When two modules would
  import each other, the one that needs the other only when a method runs imports it inside that method, with a
  comment saying why (`TransactionalConnectionFactory.get()` imports `TransactionManager`), so the other can import it
  at its top for its hints. `tests/test_transaction_type_hints.py` checks all three: hints resolve, every module imports
  first in a fresh interpreter, no `TYPE_CHECKING` anywhere in `core_lib`.
- **A service has one name everywhere: its class name in snake_case (operator).** `AdminSharedUserPreviewService` is
  `admin_shared_user_preview_service` as the importing service's constructor parameter, its `self._…` attribute, the
  host's local variable and the test's keyword. An importing service never shortens or renames it
  (`shared_user_preview_service` for `AdminSharedUserPreviewService` is a bug): a reader finds every use with one search,
  and the wiring is checkable by name. A service with a twin of the same class name in another library (`UserService`) is
  imported under an alias, and the alias names the library (`una_user_service`), never a new meaning.
- **A dict of objects is keyed by the object**, so `==` decides, never by its `hash()` number: two in-memory sqlite
  engines share a hash but are two databases.

**When the design changes, delete what the old one left behind:** classes, fixture parameters, docs, docstrings, tests
of removed behaviour.

**A feature switched off "for now" is not a design change: keep its code (operator).** It is turned off in one place (a
named constant every surface showing it reads, or its call commented out under a line saying it is off for now) and
nothing is deleted, so turning it back on is one change.

---

# Scaffolding skills — MANDATORY routing gate (do not skip)

Copy-paste-ready guides for building each part of a core-lib live under
[`skills/`](skills/). They are **tool-neutral** (plain Markdown with
`name` / `description` front-matter), so **any** AI agent can read and follow
them — there is exactly one copy, and this table is how you reach it.

**This is a hard rule, not a suggestion. Before you create or modify any
core-lib part in the table below, you MUST first load — open and follow — the
matching skill.** Loading is not a judgment call: match the row and load the
skill *before* writing code. Never write core-lib code from memory when a
matching skill exists. If more than one row matches (e.g. a new entity that
also needs a migration), load all that apply. For a brand-new library, load
`core-lib-new` first, then each per-part skill as you reach it.

| If you are about to… | You MUST first load |
|---|---|
| add or change an entity / table / model / column / nested enum | [`skills/core-lib-entity/SKILL.md`](skills/core-lib-entity/SKILL.md) |
| add or change a DataAccess / DAO / repository / query / get_by / list / filter | [`skills/core-lib-data-access/SKILL.md`](skills/core-lib-data-access/SKILL.md) |
| add or change a Service / business logic / public method / caching / invalidation | [`skills/core-lib-service/SKILL.md`](skills/core-lib-service/SKILL.md) |
| add or change a client for an external HTTP API (REST/JSON, OAuth, any provider reached over HTTP) — `client/` on `ClientBase` | [`skills/core-lib-client/SKILL.md`](skills/core-lib-client/SKILL.md) |
| add or change an SDK-backed backend (object storage, a driver that owns its connection) / connection factory | [`skills/core-lib-connection/SKILL.md`](skills/core-lib-connection/SKILL.md) |
| add a migration / alter / create / drop a table, column, index, or constraint | [`skills/core-lib-migration/SKILL.md`](skills/core-lib-migration/SKILL.md) |
| add / fix / restructure tests or raise coverage | [`skills/core-lib-tests/SKILL.md`](skills/core-lib-tests/SKILL.md) |
| create / bootstrap a whole new core-lib from scratch | [`skills/core-lib-new/SKILL.md`](skills/core-lib-new/SKILL.md) |
| write ANY helper / utility / decorator / converter / guard / parser, or a `helpers.py` — **check what `core_lib` already ships first** | [`skills/core-lib-reuse/SKILL.md`](skills/core-lib-reuse/SKILL.md) |
| add / change / raise / catch any exception, error class, error code, or validation-failure type; pick an HTTP status | [`skills/core-lib-error-handling/SKILL.md`](skills/core-lib-error-handling/SKILL.md) |

**Adding a skill? This table is not the only place it must appear.** Add the row here AND in `core_lib_generator/template_core_lib/AGENTS.md`, which carries a convenience copy that every generated lib ships — a skill missing from that copy is one a generated lib is never told to load. (`core-lib-new` is the one deliberate omission: a generated lib already exists.)

---

# Core-Lib Rules — this library is AGNOSTIC

This package is a **standalone, product-agnostic library**. Treat it as if it
will be published on its own and dropped into any application that has never
heard of this project. It must know nothing about the host that consumes it.

**"This package" means core-lib itself AND every `*-core-lib` built on it.** core-lib is the most agnostic of
all, one level further: it knows nothing about the products that use it, and nothing about the libraries built on
it either. So in core-lib's own source, tests and docs:

- No product name and no product domain (users, matches, payments, phone numbers — whatever one product is about).
- No sibling library's name, import, entity, enum or constant; core-lib never imports a `*-core-lib`.
- A helper belongs here only if any library could use it unchanged (a decorator, a converter, a validator of a
  general format). A helper about one library's data goes in that library ("The other direction" below); a helper
  about one product goes in that product.

The test for a change to core-lib: would it make sense to a library that has nothing to do with the one you are
working on? If it only makes sense for that one, it is in the wrong package.

## No host or product knowledge — anywhere

The name of the host application or product (its brand, its CLI, its env-var
prefix) must **NOT** appear **anywhere** in this library — not in source, not in
tests, not in comments, not in docstrings, not in field names, not in fixtures.

- This library reads **generic, library-owned** names (its own env vars / config
  keys) or — better — takes everything it needs through **constructor params /
  function arguments**.
- It NEVER reads a host-specific env var. The host owns its own config and
  **bridges** it: it passes the value in (a param) or exports it under the
  generic name this library reads.
- Product-specific TEXT (prompts, operator messages, workflow wording, brand
  strings) is **injected by the caller** as a parameter — never hardcoded here.
  It is a **required** config key or argument with no default — a default
  would be one product's wording, and a fallback hides a host that forgot it.

## The library is the TOOL — never an instance of it

Agnosticism is not only about names. **A core-lib knows nothing about who uses
it, or what they use it for.** It ships the mechanism; every particular
configuration of that mechanism belongs to the caller.

This catches things the brand-name rule above lets through. A list like:

```python
NON_NEGOTIABLE_TOPICS = ['children', 'money', 'faith', 'location', 'timeline']
```

contains no product name and would pass the litmus test below — a stranger
could still use the package. It is still wrong. Those five topics are one
product's decision about one questionnaire. A library for scored assessments
has no opinion on whether "faith" is a topic, exactly as a charting library has
no opinion on which metrics you plot.

**The test that catches it: could a second, completely different customer use
this library for their own instrument without editing a single line of it?** If
adding a third of anything means editing library source, the library has
absorbed content that belongs to the host.

The tell is almost always a **branch, or a table, keyed on a specific
instance**:

```python
if key == FIVE_FACTOR_KEY:                 # <- the library now knows an
    return five_factor_definition(fields)  #    instrument by name
if key == NON_NEGOTIABLES_KEY:
    return non_negotiables_definition(fields)
raise ValueError('unknown built-in "{}"'.format(key))
```

Replace it with a **generic codec**: store the caller's configuration, hand it
back, and never look at what it means. Then a third instrument is a row in a
table, not a commit.

Concrete examples of content that must live OUTSIDE the library — in the host,
in `tests/`, or in `examples/`:

- Named instruments, questionnaires, templates, or presets
- Domain vocabularies (topic lists, category names, tag sets, status labels)
- Tuned magic numbers that encode a product judgement (a specific cutoff, a
  specific band boundary)
- Any "built-in", "default", or "starter" content shipped for convenience

Providing a *shape* is fine — `AnswerSetDefinition`, `bands`, a cutoff
**parameter**. Providing *the* answer set, *the* bands, or *the* cutoff is not.

A useful sanity check: a library's own `examples/` and `tests/` are where a
realistic, named configuration SHOULD live. It proves the mechanism works on a
real case without the mechanism knowing the case exists. If your flagship
example is importable from library source rather than from `tests/` or
`examples/`, that is the smell.

## Preset rows a host adds to a library table (operator)

A preset is a row users create their own records from. Its content is the host's, so it never lives in library source.
When you write presets for a host:

- **Only the basics:** what the record needs to exist (name, type, its texts and choices). Never copy the settings of
  an existing record (visibility, editability, requirement flags, its colors), even when the data you were handed
  carries them: whoever creates a record from the preset chooses them, and changes them later as on any record, even
  where the host locks the preset's choices (operator). Re-copying a changed preset over its records never replaces a
  value chosen on one (operator): it fills only what is still at its default, and a setting stored per choice moves
  with its choice, not its position. A preset keeps a setting only when it cannot work without it (a lock it enforces).
- **Every choice gets a color, white `#ffffff` by default** (operator), where the record keeps a color per choice.
  Write six hex digits: a browser's color picker reads no shorter form.
- **Every user-facing text is a translation key, each choice included**, translated in every locale file of every app
  that shows it.
- **STRICT: a stored text or name is a whole translation key, namespace included; a choice is short, under a stored
  prefix** (operator). A preset's choices are short names, and the record stores the namespace they share beside them
  (`options_i18n_prefix: <namespace>.<preset>.options`). An app translates `<prefix>.<choice>` and shows a choice with
  no such key as written, so a choice a user types reads as typed. That is the only key an app puts together: never
  from a prefix it hard-codes, and never for any other stored string.
- **STRICT: name a new key the way the app names its keys** (operator): where they are camelCase, never snake_case.
  An underscore belongs only in a segment copying a code name the key is looked up by (a column, an enum member), or in
  a plural suffix. Read the app's locale file before naming a key.
- **A choice with a key is never shown untranslated** (operator): every place an app shows a stored choice translates
  it through one shared function that takes the choice and the prefix, while the saved and sent value stays the short
  choice. Store the prefix only after finding each of those places (forms, tables, filters, chips, comparisons,
  charts, editors) and checking that each has the record's prefix at hand.
- **No opt-out choice** such as "Prefer not to say": whoever wants it adds it to their own record.
- **Hand the rows over as SQL in a Markdown file** in the host's repository when they are added by hand. A one-off
  query repairing rows already added is given in chat and never kept in that file (operator).
- **All the rows go in one bulk `INSERT`** (operator), so either all are added or none.
- **Before it, fix the id's auto-increment** (operator): a row once inserted with a hand-written id leaves the sequence
  behind and the next insert fails. Write a block that is safe to run on a healthy table: create the sequence if it is
  missing, make it the column's default, and set it past the highest id, soft-deleted rows included.
- **Timestamps in that SQL are a plain `NOW()`** (operator), with no time zone conversion.
- **Instructions and placeholders follow the next section.**

## Instructions and placeholder text for form fields (operator)

Wherever you write a form field's instructions or placeholder, write them as a UX writer would: clear, short and
natural.

1. Instructions are friendly, simple and conversational. They **start with "Need help?"**, followed by useful guidance.
2. Placeholders are short, clear and about the question: a natural example, or a prompt saying what to enter or select.
3. Don't repeat the question when you don't need to, don't over-explain a clear one, and keep instructions short.
4. By field type: a text field says what information to give; a textarea invites the user to elaborate, with examples
   where they help; a dropdown says what to select; a multi-select says **"Select all that apply."**; a yes/no stays
   simple ("Select yes or no"); a conditional field says when to fill it ("If yes, please...").
5. **Keep the question's wording and meaning.** Never rewrite or rename it unless asked.
6. Don't invent questions or fields. Keep the options you are given, and reword them only when asked. Text never names
   a choice the field doesn't offer.
7. Use inclusive, respectful, professional language, in every translation too.
8. A field type the operator names is kept. With only a question, pick the best type. Asked which type fits, recommend
   one and say briefly why.

When the operator asks for the texts in chat, handle each question on its own, with no extra introduction, conclusion
or explanation:

> **Type:** Text / Textarea / Single-select dropdown / Multi-select checkboxes / Date picker / Yes-No
>
> **Instructions:** *Need help? Share your hobbies, interests, favorite activities, and how you enjoy spending your
> free time.*
>
> **Placeholder:** Describe your hobbies, interests, and how you like to spend your free time.

The italics only mark the instructions in chat; the stored text has no asterisks.

## Store one unit, convert only for display (operator)

A measured quantity (a length, a weight, a distance) has one stored unit, metric, in whole numbers. The library and
its host never learn a second one.

- **The column holds that unit**, and so does everything that reads or writes it: arguments, returned dicts, filters,
  search indexes, import and export. A comment on the column, or its name, says which unit it is.
- **Another unit is only a way of showing the value**, applied where it is shown, by whoever shows it. It is never
  stored, and a library function never takes a "unit" argument to return a converted number.
- **Limits are in the stored unit**, declared once in a constants enum the validator reads and clients are sent,
  never repeated in another unit.
- **A picker in the other unit keeps the stored values and only renames them**, so a picked value is never converted
  back, which would drift by a rounding.
- **Text being imported is read as the stored unit only.** A value naming another unit is refused, never stored as if
  it were the stored one.

## The other direction: the library owns the rules about its own data

Agnosticism keeps the host's content OUT of the library. The mirror rule keeps the library's own knowledge IN it:
**every rule about what the library stores — a value's shape, whether a value is valid, how to encode or decode
it — is a public helper in the library, even when only one host calls it today.** The library defines the data, so
it is the one place that can say what a good value of it is; a check written in the host is re-written by the next
product that uses the library, and the copies drift.

The test: **would a second, completely different host storing the same thing need this function?** If yes, it is
the library's. For a library storing user-defined fields: "is this a valid phone number value", "is this one of the
field's options", "turn the stored phone value into a dialable number" are the library's; "the API refuses photo
uploads" or "this endpoint answers 400 with no body" are the host's policy.

What the host owns stays a parameter: the helper takes the field's options, the host's key names, a threshold —
never reads the host's config or constants. The host then calls the library helper and adds only its policy around
it (which status to answer, what to log). Example: pii-core-lib removes the strings it is given (`scrub(strings_to_scrub=)`,
in the same pass as its patterns) and never knows what they are; the admin backend passes the client's own first,
middle and last name, and decides that the shared user card is where that runs.

**A rule every write of a row must obey runs inside the library's own write method, never in a host's service before
it (operator).** The library's Service `update` refuses (400 / 409 / 422) for every caller; a check one host runs
before calling it is skipped by every other caller (§6.3). Example: objective_love's `OrganizationService.update`
applies `organization_helpers.py`'s rules to the tenant owner's Settings, the LLM tools and the internal onboarding alike.

**When a second host needs code the first host already wrote, move it into the shared library and point both at
it — never a copy in the new host (operator).** The first host must keep working: its callers import the library,
and a thin wrapper stays in that host only for what it alone adds, passed in through a neutral parameter. The same
holds for any package two products share, UI code included.

**A host that reads another product's tables builds the core lib that owns them, as ob-love-bridge builds
`AdminCoreLib` (operator).** The internal admin reads the customer admins (`admin_user`) through `AdminCoreLib`, whose
config, wheels and secrets it then carries; never a copy of the entity, a query of its own, or an HTTP call to the other
app. A read the host needs and the lib lacks is added to that lib.

Do not confuse this with "fix the consumer, not the shared library": that rule is about not bending a shared
library to work around a consumer's problem. A rule about the library's own data is not a consumer's problem; it
was missing from the library.

## Only what is needed: reuse the path that exists, let wrong input fail (operator, every repo)

The operator's basic rule, for every library and every host.

- **Unsure of the approach, ask before writing code (operator).** Where the data comes from, which lib builds what, a
  write that changes who may do something: name the options and wait for the answer. Never start editing and ask after.
  A repository or code the task needs and the workspace lacks stops the task: say which and wait for it, never guess it.
  A repo with a sibling of its kind (a second admin app, another core-lib) takes the sibling's structure as it is:
  what the sibling has no example of is asked for first, never invented.
- **Never a new utility beside one that exists.** Before writing code, find where the system already does the job and
  call that path: a new route that uploads a file is one call to the service that already uploads it, with no
  validator, pattern or upload helper of its own.
- **No repeated logic, in any file (operator, strict).** The same logic never stands twice, in no layer of a library or
  a host: service, DataAccess, API client, route, screen, store, hook, stylesheet, test. Two functions that differ only
  in a value or in the call they make become one that takes that difference, and the older code moves onto it in the
  same change. Before saying a task is done, list every function the whole change adds and compare each with its
  neighbours and with the one it was modelled on (how: `skills/core-lib-reuse/SKILL.md`, "No repeated logic").
- **One route serves one record or many: a list, and one record is a list of one (operator).** A call that can act on
  several records takes their ids as a list (`user_ids`), and the service runs the per-record rule for each. Never a
  second, bulk route or method beside the single one.
- **No wrapper around one call.** Write it at the call site: `Thing.Kind(kind)`, never a `to_kind` / `is_x_allowed` /
  `assert_x` function around a single line, and no reason or key constant only such a wrapper needs.
- **Wrong input fails; don't handle every small thing.** A bad value raises where it is used (the enum's `ValueError`,
  the database's error) and the host's existing error handling answers it (`@HandleException`). Add no pre-check,
  translation or message for it. A rule that protects the data (a lock, an ownership check, a validity rule the
  library owns, above) still raises on purpose.
- **Let it fail (operator).** A status a called function raises (a getter's 404) is never caught to return `None` or
  a default, and never pre-checked to avoid it (`if not rows: return None` before a call that already raises): it goes
  up to the host's `@HandleException()`, so every route carries that decorator. The one catch left is a find-or-create,
  where the absence starts a write: it catches only 404, inline (skills `core-lib-reuse`).
- **A route calls one service method (operator).** An answer built from several services is one Service method that
  calls the owning services and returns `asdict` of one dataclass (§4.1); the route only reads the session and calls
  it. The admin backend's Journey tab: `AdminUserJourneyService.get_for_user` returns `UserJourney` (items plus the
  funnel position).
- **A check goes where access is actually missing (operator).** A Service never repeats a check (a plan, a role) that
  the routes serving the same data lack: it protects nothing. A route that sends another module's data, which its own
  gate doesn't cover, checks that module in the Service with the existing cached check (the admin backend's
  `has_license`).
- **Build only on what the other side really serves (operator).** Before code calls another service's or library's
  route, method or event, read the code that serves it and send exactly its path, names and values. Never write a call
  for one that may exist later, never add a step the other side already takes itself, and remove what a merged change
  added that nothing needs.
- **A member of a family supports what its siblings support (operator).** A new or lagging one, and one that wraps
  another, takes the same option under the same name and default and passes it through, so a feature the caller has
  on its siblings works on it too. See how the siblings do it before adding it; never a second way.
- **A name shown in two places reads one source (operator).** A message naming a form field calls the function the
  form takes its label from, never a second lookup (a stored definition's name or display label): the words differ by
  language, and a stored label can outlive the setting that chose it.
- **No auto-save unless the operator asks for it (operator, every UI).** A settings form or edit drawer calls the
  save API only when its Save / Create button is clicked, creating and editing alike; until then every change, a
  dropdown pick included, stays in the form.
- **Visitor text says what happens next, never how the system treats them (operator, every UI).** No "if <email> has
  a profile with <organization>, …" on a confirmation, and no note under an input about what it does not do ("it does
  not sign you in").

## Before writing a helper, check core-lib for it

**Use only existing tools — write no new code they cover (operator, strict).** Before writing any function, helper,
wrapper, constant, data-access method or service, search `core_lib` (its helpers, decorators, connections) and, in a
`*-core-lib`, the libs it imports. Use what does the job even when it is a near fit: adapt the call site, never a
variant. New code only for what nothing existing does, the smallest change, and the summary names what was searched.

**A constant is searched like a helper, by what it holds and in every repo (operator, strict).** Before declaring a
constant, enum, key, map or list of enum members, grep every repo of the task for its value and its members together,
not only for the name you would give it: the existing one usually has another name. Found: import it, or build on it
(`BASE_KINDS + (...)`). Found in a repo this one can't import: it moves to the lowest lib both import. The summary
names what was searched and what was reused. How to grep: `skills/core-lib-reuse/SKILL.md`.

**No overbuilding (operator, strict).** Build only what the task asks: no rule tables, enums, status markers, retries, background workers, config or parameters for cases the task does not name, and no flexibility "for later". The smallest code that does the job; when in doubt, leave it out.

The third form of the same mistake. A mirror type re-declares a shape; a
re-typed constant re-declares a name; a hand-rolled helper re-declares
BEHAVIOUR that already exists one package down — and this one hides best,
because the copy is usually thinner than the original and looks correct.

`result_to_dict` walks an entity's columns and converts enums to ints,
datetimes to epoch floats and Decimals to floats. A hand-written encoder that
"handles enums" passes a Decimal straight through — and every payload in the
library now goes out under two slightly different projections, one of which
nobody remembers exists.

Grep before you write. If core-lib does 80% of it, call it and add the 20%:

```python
encoded = result_to_dict(value)          # core-lib's job
return {k: v for k, v in encoded.items() if k not in _NOT_IN_A_TEMPLATE}
```

Do NOT assume the reverse exists. `result_to_dict` is encode-only; there is no
decoder, no argument-guard helper, no "get or None", and no transient-default
mixin. Writing those is right — say in the docstring that you checked, so the
next reader does not re-check.

**Full inventory: [`skills/core-lib-reuse/SKILL.md`](skills/core-lib-reuse/SKILL.md)** — every decorator and helper module `core_lib` ships, what it does NOT ship, and the traps in adopting `result_to_dict`. Load it before writing any helper. The three that bite most often:

- **A decorator usually already does it.** Before hand-writing a try/except or a conversion loop, check `@ResultToDict()`, `@NotFoundErrorHandler()`, `@DuplicateErrorHandler()`, `@Cache`, `@Observe`, `StatusCodeAssert`. A dict-building loop over `__table__.columns` IS `result_to_dict` with every conversion removed.
- **`@NotFoundErrorHandler()` is not a get-or-none.** It goes the other way — falsy result → raise 404 — and it is already on the CRUD bases' `get`. A caller lets that 404 fail (operator, "Let it fail" above): never a catch to return `None`, never a get-or-none / `find_*` wrapper or `row_or_none` helper. Only a find-or-create, where the absence starts a write, catches it inline, and **only** 404: a bare `except StatusCodeException:` also swallows a 409, turning a real answer into "not found".
- **`result_to_dict` only converts values INSIDE a structure.** `result_to_dict(a_datetime)` returns the datetime unchanged. Convert a hand-built dict by decorating the METHOD with `@ResultToDict()`, not by calling the function per field. (Then mind the str-enum key trap — §skills.)

### Every lib keeps a helper map in its own `AGENTS.md`

A `*-core-lib`'s `AGENTS.md` carries a **Helper map**: one line per function in its `helpers.py` and `*_helper.py` modules, plus the constants other modules import, saying what each does. Read it before writing a helper, since the one you need may already sit one module over, and add, rename or remove the line in the same change as the code. A lib without a map gets one the first time someone works in it.

**A helper two packages need lives in the lowest one both import (operator).** When a lib and a project or lib that imports it carry the same logic, it moves into the imported lib and both import it; a domain-free one both could take from `core_lib` goes to `core_lib`. Never a copy on each side. The lib ships before its importers use the helper.

### Use the call that already returns it — no new function per field

**Details of the people or things a list's rows point at (operator):** never a join across libs, never the details copied into each row. Collect the distinct ids once per response and read each through its owner's cached `get`; the host keeps the map beside the list (the admin chat's `senders`).

Before adding a DataAccess query or Service method, check whether an existing call already returns the data. Reading one column of a row the service already `get`s (cached) is `service.get(id)[Entity.column.key]` at the call site — not a new `get_<column>(id)` pair in the DataAccess and Service. A new function needs a reason the existing one cannot serve; "it reads only one field" is not one.

### Part of a row: the owning Service returns it, a caller never cuts rows down

A service or host that fetches rows and keeps some keys (`{key: row[key] for key in WANTED_KEYS}`) cuts in the wrong
place. The library that owns the entity returns what its callers need, and the read decides how:

- **Nearly the whole row** (all but bookkeeping such as `deleted_at`): return the entity as its query returns it.
  Never narrow a query to drop a few columns nobody reads; sending them is fine.
- **A field set of one row a cached getter already returns**: a method on the entity's Service reads that getter and
  keeps the set; every reader calls it, host included. No new query. Rows of another table shown beside a list (the
  members of each item) are this case too: one cached call per distinct id, not a new `IN` query.

  ```python
  def get_summary(self, member_id: int) -> dict:
      member = self.get_full(member_id)
      return {field.key: member[field.key] for field in MEMBER_SUMMARY_FIELDS}
  ```
- **Many rows nobody has fetched** (a list or report query): the DataAccess query selects the columns the list shows.
- One column of a cached row, for a check, is the section above: `service.get(id)[Entity.column.key]`.

## Every decorator is a thin wrapper over a plain function that does the job

Write the function first, then a decorator that calls it. That is how core-lib's own decorators are built:

| Decorator | Calls |
|---|---|
| `@ResultToDict()` | `result_to_dict(value)` |
| `@HandleException()` | `handle_exception(func, *args)` |
| `@RequireLogin()` | `require_login(policies, view, *view_args)` |
| `@Cache(...)` | `build_function_key(...)` for the key, and the handler from `CoreLib.cache_registry.get(handler_name)` for `get` / `set` / `delete`. Both work without the decorator, but its get-or-compute branch still sits in the wrapper, so do not copy that part |

Two reasons:
- **Unit tests call the function directly**, with plain inputs. They don't need to decorate a throwaway function to reach the logic.
- **Any caller can use the function independently**: on a value it already holds, from a job or a script, or wherever a decorator does not fit.

The decorator only passes the decorated call's arguments to the function, as they came. `@RequireLogin` hands `require_login` the view's arguments unchanged, and the function finds the request in them. A decorator that takes an argument apart for the function to put back holds the same branch twice, and a direct call cannot reach the decorator's copy. Likewise, a check the function already runs is not repeated in the decorator.

Any other logic left in the decorator is logic a direct call silently misses. While binding the request for error middlewares lived in `@RequireLogin`, a direct `require_login(...)` call reported `request=None` to every middleware.

## The entity IS the type. Do not mirror it in a second class.

The same rule as names, one level up: an entity already declares a shape, so
nothing else declares it again. A parallel `*Definition` / `*DTO` / `*Model`
dataclass that mirrors a table is the same duplication as a re-typed column
name, and costs more - now there are two classes, two field lists, and a
conversion layer whose only job is to move values between them.

```python
# WRONG - a second declaration of a shape the entity already owns
@dataclass
class ScaleDefinition:
    key: str
    name_key: str
    direction: Direction
    raw_min: Optional[int] = None
    ...          # every one of these is a column on AssessmentScale

def build_definition(rows): ...   # ~100 lines that exist ONLY to convert
```

Pass the entity. A detached SQLAlchemy instance reads its attributes fine after
its session closes, deep-copies, and pickles - so it works in a pure function,
in a cache, and in a test with no database. Verify those three for your session
config before assuming otherwise; they are the only things the mirror class
actually bought.

**The usual excuse and why it does not hold.** "The pure layer must not import
SQLAlchemy, so the arithmetic can be tested without a database." Check whether
it already imports the entity modules for their ENUMS - it almost always does,
so the boundary is already crossed and the mirror is buying nothing. The real
boundary worth keeping is *no session, no I/O*, and a detached instance honours
it.

**When a second type IS justified** - and say which in a docstring:

- It carries fields NO table has (a computed result, a comparison of two rows).
- It is a genuinely different shape: a tree, a union, several tables merged.
- It is a narrowing you must enforce - a caller may set these three columns and
  no others. Prefer the `RuleValidator` allow-list for that; it is the
  mechanism core-lib already provides.

A rename or a denormalisation is NOT a justification. `question_config_id` for
the entity's `id`, or `scale_key` for a resolved `scale_id`, is a property or a
join - not a reason to declare a whole second class.

**The check:** list the mirror's fields against the table's columns. If the
mirror adds nothing but `id` under another name, delete the mirror. If a
`build_*` / `to_*` / `from_*` function exists whose entire body is field-for-field
assignment, that function is the receipt.

**Audit BOTH directions, and count renames.** Two traps that hid real mirrors
for a whole review cycle each:

- Only the INPUT side got audited first. The result types - what a pure
  function RETURNS - were mirrors of the very rows the service then wrote them
  into, and the persist method was a field-for-field copy between them. Check
  what comes back, not just what goes in.
- The first audit asked "are the mirror's fields a subset of the columns?",
  which every renamed field defeats. `value` for `raw_value` and `points` for
  `points_raw` made a 3-of-3 mirror read as "no table has this shape". Map the
  renames first, THEN compare.

### Doing it without breaking things

Six things bite, in the order you will meet them. None is a reason not to do
it; all are cheap once you know.

**1. A transient entity has no defaults - and that is CORRECT. Do not "fix"
it.** A column's `default=` fires at INSERT, so an entity built in memory
carries `None` where the dataclass said `1`. The tempting move is a mixin that
applies each column's declared default at construction. Do not write one:

- Every row the library actually reads came from the database, so the default
  has already been applied. There is no production path that sees the `None`.
- `validate()` almost certainly already rejects the missing value - here it was
  `weight_not_whole: question 1 has weight None`. Substituting the default
  SILENCES that guard, so an author who omits a required value gets a silent
  `1` instead of an error.
- The only thing such a mixin fixes is test fixtures that left a required value
  out. That is a fixture bug wearing a library's clothes: set the value in the
  fixture, the way a real author would.

A mixin IS warranted for something a generated `__init__` cannot do at all -
letting an entity accept non-column attributes (its child collections) as
kwargs. Keep that narrow, and say in its docstring that it supplies no
defaults.

**2. Value equality is gone.** Dataclasses compare field by field; entities
compare by identity, so `a == b` on two separately built graphs is always
False. Any test asserting `built == restored` silently starts asserting
nothing. Compare the serialised form instead - that IS the contract.

**3. Child collections: attach them, do not declare a `relationship()`.** The
children are fetched with a soft-delete filter the ORM would not apply, and the
library never traverses them lazily. Plain attributes on the instance;
`__init__` must let them through as kwargs.

**4. Serialisation now walks further than you think.** `result_to_dict` follows
an entity's `__dict__`, so attached children come along - carrying `id`,
`assessment_id`, `created_at` and the soft-delete columns. If the output is a
TEMPLATE, filter that bookkeeping at EVERY depth, not just the top level.
A round-trip test cannot catch this: it decodes exactly what it encoded, so a
symmetric leak is invisible. Assert on the blob's contents directly.

**5. Renames break assignment silently.** `response.points = 5` on a dataclass
set a field; on an entity it creates a stray attribute nobody reads, and the
guard checking `points_raw` never fires. Grep for `.<old_name> =`, not just
reads.

**6. The codec gets SIMPLER afterwards - delete the dead half.** Once nothing
passed in is a dataclass, the `dataclasses.fields` / `typing.get_type_hints`
machinery is unreachable. Coverage will tell you; the encoder shrinks to
`result_to_dict` plus a filter, and the decoder to a column walk.

## An entity is DATA. core-lib is not Active Record.

An entity declares columns and nothing else: no query methods, no predicates,
no `@property` that derives an answer, no lookups over its own children. Put
those in the service layer.

```python
# WRONG - Active Record. The entity is answering questions about itself.
class Assessment(Base):
    scoring_mode = Column(IntEnum(ScoringMode), nullable=False)

    @property
    def is_categorical(self):
        return self.scoring_mode == ScoringMode.CATEGORICAL

    def scale(self, scale_key):
        return next((s for s in self.scales if s.key == scale_key), None)

# RIGHT - the entity holds the column, the service reads it.
def is_categorical(assessment) -> bool:
    return assessment.scoring_mode == ScoringMode.CATEGORICAL

def scale(assessment, scale_key):
    return next((s for s in assessment.scales or [] if s.key == scale_key), None)
```

**Why this is structural, not stylistic.** Every Service returns plain dicts
through `@ResultToDict` - that is the contract with a host. So a host NEVER
holds one of these objects. A method on an entity is therefore reachable only
from inside the library, by code that already sits in the service layer and
could have called a function. It buys nothing and costs the layering: `data/`
starts holding logic, and `service/` stops being the only place that knows how
a thing is interpreted.

It also drags the entity somewhere it must not go. `is_categorical` needs
`ScoringMode`; a lookup over children needs to know children exist. Soon the
entity imports half the domain, and `data/` - the layer everything else depends
on - depends back.

**The check:** open every file in `entities/`. `grep -c "def "` should be zero,
with no exception - not even an `__init__`.

If you need an entity to accept a NON-COLUMN kwarg (a child collection
attached when a row is read as part of a larger object), you do not need an
`__init__` for it. Declare it as a plain class attribute with a safe empty
default:

```python
class Thing(Base):
    id = Column(INTEGER, primary_key=True)
    children = ()          # not a column - a default, and a declaration
```

SQLAlchemy's declarative constructor accepts any kwarg for which
`hasattr(type(self), key)` holds, so `Thing(children=[...])` already works. A
mixin that pops those kwargs and re-sets them reimplements the base class.

**Where the logic goes.** The service layer, as plain functions taking the
entity as the first argument. If several services need them, one module owns
them; import the MODULE and qualify the call (`definition_loader.scale(...)`)
rather than the bare names, which collide with the local variables these
functions are usually assigned to.

## A DataAccess holds NO business logic. The RuleValidator does the checking.

A DataAccess assembles a payload and runs a query. It does not decide whether
its arguments are acceptable — that is a judgement about the operation, and the
operation belongs to a Service.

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

There is no corrected version of that method — the whole override goes (§5.1).
Each of the three moves somewhere that already exists:

| what it is | where it belongs |
|---|---|
| `raise_if_not_positive_int('x', x)` — an argument guard | the **Service** method that owns the operation |
| a domain rule (`must name one of A or B`) | **`validate()`**, at publish time |
| "must be an int / max length / a rule no column type carries" | the DataAccess's **`RuleValidator`** |
| "may not be null / must be present" | the **column** — `nullable=False` |

**One validator, and it is the one `CRUD.__init__` already took.** core-lib runs
that same list strictly on update and non-strictly on create, so a key with NO
rule reaches its column unchecked on the way in — which means an append-only
table whose allow-list is EMPTY validates nothing on the one path it uses.
Write the columns into that single list rather than adding a second
`create_rule_validator` (which could only run from inside an override you are
not allowed to write). Do not restate what the column already declares: the
database raises `IntegrityError` on a null `nullable=False` column by itself.

**Read methods take what they are given.** With the guard gone, a `None`
parent compiles to `IS NULL` and returns an empty list — never another
tenant's rows. The Service that called it has already guarded; a second check
in the DataAccess is a copy of a decision made one layer up.

**The check:** `grep -n "raise ValueError\|require(" data_layers/data_access/`
should return nothing but comments. A domain rule that is ALSO enforced in
`validate()` is not defence in depth — it is a second copy that can disagree.

## Every class declares what layer it is in

- Everything in `data_access/` extends **`DataAccess`** - including shared
  bases and mixins. That marker is what identifies a class which opens a
  session and returns rows, and a shared reader written as a bare `object` is
  the one thing in the folder not saying what it is.
- Everything in `service/` extends **`Service`**.
- A shared base sits ALONGSIDE the CRUD base rather than replacing it when its
  users need different CRUD behaviour (one carries a delete token, another does
  not). The MRO linearises cleanly with the marker resolving last:

      ThingChildDataAccess -> ChildDataAccess
                           -> CRUDSoftDeleteWithTokenDataAccess -> DataAccess

- The corollary: if a module under `service/` is not a Service, it does not
  belong there. `data_access/` and `service/` are layers, not folders to park
  things in.

## Minimal dependencies

- Import only **stdlib + third-party** packages. Do not import sibling libraries
  peer-to-peer; depend only on a declared shared base, if one exists.
- **That includes a shared vocabulary.** A core-lib never imports a type, enum,
  constant or helper from another `*-core-lib` — not even an enum both libraries
  mean the same thing by, and listing the sibling in `requirements.txt` does not
  make it allowed. The only shared base is `core_lib`. A lib that branches on a
  vocabulary declares its own enum; the **host** that composes both libs maps one
  onto the other (by member name, e.g. `TheirStatus[ours.name]`) and pins in its
  own tests that the two enums keep the same members. Guard the lib with an AST
  test: no import whose top-level module ends in `core_lib` other than `core_lib`
  and the lib itself, plus a planted-import test so an empty result can't mean
  the walk broke.
- No compatibility shims, barrel files, or re-export-only modules — import from
  the real module. `__init__.py` files stay empty package markers, and the
  package root's holds only `__version__`, with no import and no `__all__`. A
  re-export there breaks the build; §1 owns the full rule.

## Self-contained and fully tested

- Tests live **inside this library**, never in a top-level/host test folder, and
  never importing host code or a host test package. A test in this library tests
  **only this library**.
- **100% coverage** — every public function, every input permutation.
- **One end-to-end flow test** (`test_flow.py`) driving the primary workflow A→Z
  against mocked I/O (`unittest.mock`; no network, no DB, no real subprocess).
- Fixtures use **generic example data** (`acme/widget`, `reviewer`, `PROJ-1`) —
  never product-flavored names.

## When a feature needs host-specific behavior

Do NOT reach back into the host. Add a **parameter** (constructor or function
arg) with a safe agnostic default, and let the host pass the value in. If you
find yourself typing the product/host name, a host env-var prefix, or
host-specific text in this library — stop, and inject it instead.

## The agnosticism litmus test

Two questions, and BOTH must pass. The first catches host names; the second
catches host *decisions*, which is the one that gets missed:

1. Could you publish this package as-is, with its tests, to a public registry
   and have a stranger use it without ever learning what application it came
   from?
2. Could that stranger build their OWN instrument, template, or preset on it
   without editing a line of library source? If "add a third one" means a
   commit here, the library is carrying content that is not its own.

If the answer to either is no, the fix is never to rename the offending thing.
Move it out: take it as a parameter, or let the caller store it and hand it
back. The library keeps the mechanism; the caller keeps the meaning.

---

## Repo-specific context

- If prompt-related code changes again, treat `core_lib/helpers/shell_utils.py` as the source of truth for exported names.
- Before mass-renaming prompt helpers, scan the repo with `rg` for both imports and call sites.
- **SonarCloud checks every PR (project `shay-te_core-lib`), and small readability findings block it**, so keep helpers simple. Read a PR's open findings without a login: `https://sonarcloud.io/api/issues/search?componentKeys=shay-te_core-lib&pullRequest=<n>&issueStatuses=OPEN,CONFIRMED&ps=500`. A finding in a test is fixed directly (the shapes Sonar rejects: `skills/core-lib-tests`); one in library code is explained to the operator before anything changes (operator rule). A pattern kept on purpose takes `# NOSONAR - <why>` on the flagged line, as `TransactionManager`'s `except BaseException` does (an interrupt must still end the other connections). An `__exit__` that never swallows an error returns `None`, never a constant `False` (S3516).
- **Read config directly; never defend it.** Access required config straight off the `DictConfig` by attribute — `conf.core_lib.<section>.<key>` (e.g. `conf.core_lib.extraction.ocr_languages`, `conf.core_lib.extraction.confidence_threshold`). Do NOT wrap config reads in `.get(section, {})`, `or {}`, `try/except`, or a default value. Missing/malformed config must fail loud at construction — a silent fallback to a default hides the misconfiguration and is strictly worse than crashing. The only thing allowed to wrap a config read is a pure type coercion of the read value (`float(...)`, `tuple(...)`) because env-sourced values arrive as strings / OmegaConf nodes — that is not a fallback. (One sanctioned exception: a connection-factory VALIDATION layer may read with `config.get(...)` because its whole job is to raise its own, better error for every missing key — see §10 of the recipe below.) Tests construct the lib with a real `OmegaConf.create({...})` and assert that an absent key raises `omegaconf.errors.OmegaConfBaseException`, not that it defaults.
- **Never commit `coverage.py` artifacts.** The `.coverage` SQLite file (and any `.coverage.*` parallel-run shards) is a local run artifact — it must never be tracked. If you run `coverage run`, delete the resulting `.coverage` before staging and confirm `git ls-files | grep '^\.coverage$'` is empty. Where a repo has coverage entries in `.gitignore` (the newer libs), keep them; add them when introducing coverage to a repo that lacks them. The `.coveragerc` config file IS tracked — only the data file is ignored.
---

# Building a new `*-core-lib` from scratch (canonical recipe)

This is how EVERY new core-lib in this workspace is built. It is distilled from the real libs — an older lib, an older lib, an older lib, an older lib, the reference lib, a newer lib — plus every correction the owner made while the reference lib was being brought up to standard. Follow it exactly. Every "small thing" here cost real debugging time or a review rejection.

**How to read this document:** the older libs predate several of the owner's newest rules; the reference lib is the most recently owner-reviewed lib and is the style reference wherever they disagree — UNLESS a bullet flags the reference lib itself as the divergence. Every known sibling divergence is flagged inline as **(divergence: …)** so that when you grep the siblings (as §0 tells you to) and find a contradiction, you know which side is canonical. If you find an UNFLAGGED contradiction, stop and ask — do not guess.

A core-lib is a composition root (`<Name>CoreLib(CoreLib)`) that wires **Services** over **DataAccess** over **entities**. Host apps touch ONLY the services exposed on the CoreLib. Dependencies point one way:

```
entities  ←  data_access  ←  service  ←  <Name>CoreLib  ←  host app / tests
```

Nothing to the right of an arrow is ever imported/called by anything to its left, and nothing skips a layer: a host or a test never calls a DataAccess; a DataAccess never calls a Service.

## 0. The meta-rule: never invent

**Before writing ANY line — file layout, decorator, helper, test idiom, naming — ask: "is this exactly how the existing core-libs do it?" If none of them does it, do NOT do it**, even if the new way seems better. The existing patterns are chosen for readability and debuggability: someone reading a failing test or a stack trace must recognize the shape instantly. Concrete inventions that were rejected in review, so you don't repeat them:

- `@property` accessors in tests that alias `self.lib.collection` as `self.service` / `self.collection_da` — rejected: "not easy to read and understand if something fails". Access is always inline and fully spelled: `self.foo_core_lib.collection.create(...)`.
- Naming the CoreLib handle `cls.lib` — rejected. It is the full lib name: `cls.foo_core_lib`, `cls.foo_core_lib`.
- Plural public service attributes (`self.documents`) — rejected. Singular, always (§1).
- A bespoke test harness that wires DataAccess + Services directly (a `library_harness.py`) — rejected: "everything comes from the core lib, this is final" (§13).
- Hand-rolled `session.add()`/`session.flush()` CRUD inside a DataAccess — rejected; CRUD bases only (§5).
- Vague variable names for composed parts — `storage = StorageDataAccess(...)` was rejected; it is `storage_data_access = StorageDataAccess(StorageConnectionFactory(storage_cfg))`. Name a variable what the thing IS.
- Defensive config reads (`storage_cfg.get('prefix_originals')`) in a composition root or service — rejected; direct attribute access, fail loud, and make sure the key ALWAYS exists in the yaml (§3). (The one sanctioned `.get(...)` site is a connection factory's validation layer — §10.)
- Standalone DB-DataAccess test files — rejected: "no one is exposing the DA; we only test what we expose, which is the service" (§13.3 — the backend *client adapter* test is the one sanctioned exception).

**The first version of a lib is the MINIMUM version.** Every public method, DataAccess query, column, config key, error class and branch traces to the ticket or to a caller in the same change — never to a scenario "that may happen" (retries, concurrency claims, account switching, a second tenant column, collaboration, tuning knobs). Later steps add them when a requirement names the need; a smaller lib is easier to review and deploy. Ask of every line: "which requirement or caller needs this today?" The same holds for a feature added to an existing lib: a method whose only consumer is a LATER step of the plan is written in that step, even when the plan lists it now. A ticket that predates the operator's latest call loses to it: a row the operator scoped down to "just the table and the one method a caller needs" gets no status column, end reason, event or journey item from the ticket's older text (objective_love's `user_connection`).

## 1. Naming (exact — no variation)

- **One concept, one name, in every layer and every repo that touches it** — route, view, service method, config key, constant, test, page and i18n key. Use the term the host uses for that person or thing; a synonym in one layer (`client` here, `public_user` there) is a defect to rename, never a style choice. A value keeps its column's name in every parameter, request key, API field and client value that carries it (operator): a task's place is `previous_task_id` all the way, never `after_task_id`.
- Repo `foo-core-lib` → python package `foo_core_lib` → main class `FooCoreLib` in `foo_core_lib/foo_core_lib.py`.
- `foo_core_lib/__init__.py` carries ONLY `__version__ = '0.0.0.1'` (plus its one comment line). **No `import`, no re-export of `FooCoreLib`, no `__all__`.** The build reads the version by importing the package (the generated `setup.py` runs `import foo_core_lib`), and that import executes `__init__.py`. A `from foo_core_lib.foo_core_lib import FooCoreLib` line there loads the whole lib (`core_lib`, SQLAlchemy, Hydra) before the build has installed any of it, and the build fails. This broke a real generated lib's build. Consumers and tests import the class from its module: `from foo_core_lib.foo_core_lib import FooCoreLib`. `from foo_core_lib import FooCoreLib` is not supported. Every other `__init__.py` in the package tree is an EMPTY file (0 bytes) — but it must exist (`config/`, `data_layers/` and each subpackage, `migrations/`, `migrations/versions/`, `hydra_plugins/foo_core_lib/`, `tests/`, `tests/helpers/`, `tests/data/`).
- Constants in `foo_core_lib/constants.py` (current convention): the cache handler key `FOO_CORE_LIB_CACHE = 'foo_core_lib'` and (if the lib fires events) the observer key `FOO_CORE_LIB_NAME = 'FOO_CORE_LIB'`. **(divergence: an older lib uses `<name>_core_lib_constants.py`; an older lib uses `constants/core_lib_constants.py` with `CACHE = 'CACHE_CUSTOM_FIELD'`; an older lib’s key is `CACHE_WORKFLOW = 'WORKFLOW_CACHE'`. New libs use `constants.py` + the `FOO_CORE_LIB_CACHE = 'foo_core_lib'` name/value shape.)**
- Per domain object `Thing`: entity `Thing` in `data_layers/data/db/entities/thing.py` (`__tablename__ = 'thing'` — singular); DataAccess `ThingDataAccess` in `data_layers/data_access/thing_data_access.py`; service `ThingService` in `data_layers/service/thing_service.py`. One class per file. A non-persisted data type `ThingResult` goes in `data_layers/data/data_types/thing_result.py` — same one-class-per-file rule, and never under `service/` (§4.1). A pure engine/helper module under `service/` ends `_helper.py` — those two suffixes are the only ones that folder allows (§6.1). Anything error-shaped goes in `error_handling/<snake_case_class>.py`, one class per file (§4.2).
- **The public CoreLib attribute is the service class name minus `Service`, snake_case, SINGULAR:** `WorkspaceService → self.workspace`, `DocumentService → self.document`, `DocumentCollaboratorService → self.document_collaborator`. NEVER plural (`self.documents` is wrong and was explicitly rejected).
- **A subclass keeps its base class's method names** (operator): every `ConnectionFactory` keeps `get()`, and a change never replaces it with a renamed method across the factories. A method added beside it names what it does: `SqlAlchemyConnectionFactory.create_connection()` always builds a new connection, while `get()` may return the open transaction's.
- **A method doesn't repeat what its class handles** (operator): `WidgetService.get` / `create` / `update` / `delete` (a host's `AdminApiTaskService.all` / `get` / ... too), never `get_widget` / `create_widget`, since the call site already reads `self.widget.get(...)`. A method names a noun only when it isn't the class's own (`set_status`, `get_summary`); a free function imported by name keeps its noun, since no class shows where it is called.
- **A function returns one type** (operator): never `self` on one branch and a URL on another. "Are these the same?" is Python's `__eq__` / `__hash__`, which `TransactionalConnectionFactory` builds from one `identity()` string.
- **A function's or variable's name says what it does (operator, workspace-wide).** A reader learns the logic from the names: a list of each chat turn's last assistant message is `turn_last_assistant_message_indexes` (from `_find_turn_last_assistant_message_indexes`), never a vague `entity_message_indexes`. When the code changes what a function does, rename it in the same change.
- The DataAccess instance is private: `self._thing_da` on the CoreLib (or a local variable in `__init__` if nothing else needs it — the older libs do that) and `self._thing_da` on the service that owns it. It is NEVER a public attribute.
- Cache key templates (current convention): `'<lib>_<entity>_{param}'`, e.g. `'foo_thing_{project_id}_{thing_id}'`, defined as module-level constants next to the service: `CACHE_KEY_DOCUMENT = '...'`. **(divergence: the older libs keys predate this scheme and live as class attributes — `CACHE_WORKFLOW_GET_{workflow_id}`, `custom_field_{id}`. New libs use the current convention’s shape.)**
- Index name constants on the entity: `INDEX_WORKSPACE_ID = 'ix_thing_workspace_id'` — `ix_<table>_<column>` for indexes (composite: `ix_<table>_<col1>_<col2>` or a meaningful pair name), `uq_<table>_<meaning>` for unique indexes (the current convention’s `INDEX_DOCUMENT_USER = 'uq_document_collaborator_doc_user'`). **(divergence: the older libs's older indexes use free-form literal names like `index_workflow_project_id` — old style, do not copy.)**
- Searchpath plugin: file `hydra_plugins/foo_core_lib/foo_core_lib_searchpath.py`, class `FooCoreLibSearchPathPlugin` (use the `...Plugin` suffix). **(divergence: the newest libs named theirs without the `Plugin` suffix; an older lib’s FILE is misnamed `*_sourcepath.py`. New libs: `_searchpath.py` file + `...SearchPathPlugin` class.)**
- Module-level tuning constants are SCREAMING_SNAKE at the top of the service module (`EMPTY_TRASH_BATCH = 10_000`, `VIEW_URL_EXPIRES_SECONDS = 900`); add a comment when the value isn't self-explanatory (the presigned-URL lifetimes carry one).

## 2. Folder tree (complete)

```
foo-core-lib/
  foo_core_lib/
    __init__.py                       # __version__ ONLY: no import, no __all__ (§1)
    foo_core_lib.py                   # composition root
    constants.py                      # FOO_CORE_LIB_CACHE (+ FOO_CORE_LIB_NAME if events)
    config/
      __init__.py                     # REQUIRED, empty — pkg://foo_core_lib.config won't resolve without it
      foo_core_lib.yaml               # '# @package _global_', env-var driven (§3.1)
    error_handling/                   # ONLY if the lib defines its own errors (§4.2)
      __init__.py
      foo_error.py                    # the base: FooError(StatusCodeException)
      immutable_foo_error.py          # one class per file, named after the class
      validation_error.py             # error-shaped DATA lives here too, not in data_types/
    client/                           # ONLY if the lib calls an HTTP API (§10a) — ClientBase subclasses
      __init__.py
      acme_calendar_client.py         # one class per file / per base URL, named <service>_client.py
    connections/                      # ONLY if the lib owns an SDK-backed backend (S3 etc.)
      __init__.py
      storage_connection_factory.py   # named after the BACKEND, no lib prefix (reference shape)
      storage_connection.py
    data_layers/
      __init__.py
      data/
        __init__.py
        data_types/                   # ONLY if the lib has non-persisted data types (§4.1)
          __init__.py
          thing_result.py             # one dataclass per file, named after the class
        db/
          __init__.py
          entities/
            __init__.py
            thing.py                  # one entity (+ its enum) per file
          migrations/
            __init__.py
            env.py                    # stock alembic boilerplate — copy from a sibling lib verbatim
            script.py.mako            # copy from a sibling lib verbatim
            .migration_ver            # latest revision number, e.g. "1" — keep in sync
            versions/
              __init__.py
              2026-06-21_1_create_db.py
      data_access/
        __init__.py
        thing_data_access.py
        storage_data_access.py        # backend verbs, if the lib has a backend (no lib prefix)
      service/
        __init__.py
        thing_service.py              # a Service class
        thing_helper.py               # a pure engine/helper — ONLY other allowed suffix (§6.1)
    observer/                         # ONLY if the lib fires events (the older libs shape)
      __init__.py
      foo_listener.py                 # FooListener(ABC) — host implements this
      foo_observer_listener.py        # FooObserverListener(ObserverListener) + EVENT_* keys
    jobs/                             # ONLY if the lib schedules background jobs
      __init__.py
      thing_due_job.py                # class ThingDueJob(Job) — file name matches the class
  hydra_plugins/
    foo_core_lib/
      __init__.py                     # empty
      foo_core_lib_searchpath.py      # FooCoreLibSearchPathPlugin
  tests/
    __init__.py
    helpers/
      __init__.py
      utils.py                        # sync_create_start_core_lib, load_config, new_project_id, seams
    data/
      .env                            # test env vars, if any (backend 127.0.0.1, …) — never the DB
      config/
        config.yaml                   # defaults: [core_lib, foo_core_lib, (foo_core_lib_test | _self_)]
        foo_core_lib_test.yaml        # test-safe overrides: the DB on sqlite (§13.5), anything not env-driven
      entities/                       # test-only stand-in entities (a test-only stand-in entity), if needed
    stub_<backend>.py                 # deterministic double for an uncontrollable backend, if needed
    test_thing_service.py             # ONE TestCase class per file
    test_foo_core_lib.py              # composed-lib smoke test (public surface only)
  core_lib_config.yaml                # repo-root compose — ONLY if the lib has install()/CLI entrypoints (stateless d2m has none)
  requirements.txt                    # RUNTIME deps only
  .coveragerc                         # if using coverage: source = foo_core_lib; omit migrations/*
  .gitignore                          # include .coverage / .coverage.* when coverage is used
  docker-compose-dev.yaml             # ONLY if the lib needs local infra (MinIO etc.)
```

**(divergence: an older lib’s test helper lives at `tests/utils/helpers.py` with holder class `FooCoreLibInstance` — directory/filename swapped. New libs use `tests/helpers/utils.py` + `CoreLibInstance`.)**

**Starting from `core_lib_generator/template_core_lib`** (copy it, rename `template` → `foo` in every case form, in paths and contents), bring it to the tree above:

- **Delete what a library does not ship:** `template_core_lib_instance.py` (a singleton is the host's choice — a host that wants one writes it), `.dockerignore` (a library has no image), `example_data.yaml`, the root `.env`, the unused `LICENSE_*` variants (keep one `LICENSE`), and the example entities, DataAccesses, services and `jobs/` once the real ones exist.
- **Move the test tree** from the template's `tests/test_data/{helpers/util.py, test_config/}` to `tests/helpers/utils.py` and `tests/data/config/` (§13.4–13.5).
- **Re-read every prose line after the rename**: a blind replace turns the English word into nonsense in READMEs, docstrings and comments ("use this calendar to start").
- **Fix `setup.py` and `MANIFEST.in`** — the template's copies break an isolated build and ship a wheel that cannot migrate (§14).

## 3. Config (Hydra) — the packaged yaml, the search path, the compose

### 3.1 `foo_core_lib/config/foo_core_lib.yaml`

- First line is exactly `# @package _global_`. Root key is `core_lib:`.
- **New libs source every value from an environment variable** with an in-yaml default — `${oc.env:FOO_<KEY>,<default>}`, nullable values defaulting to `null` — the style of the newer libs, which is the owner's latest direction. Exceptions, with NO default (`${oc.env:FOO_<KEY>}`): secrets (§13.6) and host wording ("this library is AGNOSTIC") — a default would be a committed secret or one product's text. **The DB block below follows neither rule: it is copied as written.**
- **Booleans and numbers sourced from env MUST be wrapped in `oc.decode`:** `${oc.decode:${oc.env:FOO_USE_SSL,true}}`. A bare `${oc.env:...}` resolves to a STRING — `'false'` is truthy — which silently breaks `create_engine(echo=…)`, makes `create_db` impossible to disable, and defeats `use_ssl is False` checks. This was a real shipped bug.
- **The DB block lives at the PATH `core_lib.data.sqlalchemy` — not anywhere else.** That exact path is what all DB libs share, and two framework pieces hard-code it: `CoreLib.connection_factory_registry.get_or_reg(cfg.core_lib.data.sqlalchemy)` and `Alembic.__init__`, which builds the migration URL from `core_lib.data.sqlalchemy.config.url`. The base `core_lib` group already supplies `_instance_key_: sqlalchemy_connection` and the `session` pool defaults via the config merge — your lib's yaml declares `_target_` and the keys it overrides. **Copy this block exactly into every DB lib** — it is the block the existing libs carry (`workflow`, `user_journey`): the same values, the same `session`, the `POSTGRES_*` names with no defaults (`POSTGRES_DB` is the `file`), and `port` left bare (the one `oc.decode` exception: it is only formatted into the URL). Only `version_table` differs per lib. **Never invent a lib-prefixed database key (`FOO_DB_PROTOCOL`, `FOO_DB_FILE`, `FOO_DB_CREATE_DB`, …).** The host sets one database, and a lib with its own names forces every install compose to override them: a host's install compose for the lib is `defaults:` only. Tests reach sqlite through the test yaml (§13.5), never through an env key.

```yaml
# @package _global_
core_lib:
  data:
    sqlalchemy:
      _target_: core_lib.connection.sql_alchemy_connection_factory.SqlAlchemyConnectionFactory
      config:
        log_queries: false
        create_db: false
        session:
          pool_recycle: 3200
          pool_pre_ping: false
        url:
          protocol: postgresql
          username: ${oc.env:POSTGRES_USER}
          password: ${oc.env:POSTGRES_PASSWORD}
          host: ${oc.env:POSTGRES_HOST}
          port: ${oc.env:POSTGRES_PORT}
          file: ${oc.env:POSTGRES_DB}
  alembic:
    version_table: foo_alembic_version
```

  (the reference lib currently keeps its DB block at `core_lib.data.db` and constructs the factory directly — that divergence breaks its `install()` because Alembic can't find the URL, **and the current convention’s yaml also lacks the `alembic.version_table` override, so it would fall back to the shared `alembic_version` table.** Do NOT copy either; `data.sqlalchemy` + a per-lib `version_table` is the contract.)
- `version_table` is ALWAYS overridden per lib: `task_alembic_version`, `workflow_alembic_version`, `custom_field_alembic_version` → yours is `foo_alembic_version`. Without it every lib fights over the shared `alembic_version` table in a shared database.
- **A lib whose queries must run under a DIFFERENT database login than the host's gets its own connection node** — e.g. a restricted role that may INSERT but never UPDATE/DELETE. `core_lib.data.sqlalchemy` is ONE engine shared by every composed lib, and Alembic always migrates through it, so it stays the owner/install connection. Declare `core_lib.foo_core_lib.sqlalchemy` with its own `_instance_key_: foo_sqlalchemy_connection`, `create_db: false` (the factory's code default `true` would `create_all` as the restricted login, bypassing the grants) and `url: ${core_lib.data.sqlalchemy.config.url}` as the default the host overrides. **Resolve that node before registering it** — `get_or_reg(OmegaConf.create(OmegaConf.to_container(node, resolve=True)))` — the registry stores an UNRESOLVED copy, and a detached copy cannot reach an interpolation pointing outside itself (§12). A test proves the lib's session runs as its own login (`SELECT current_user`), not the host's.
- Backend/domain sections follow the same env pattern (see the current convention’s storage block: `provider`, `region`, `bucket`, `endpoint_url`, `access_key`, `secret_key`, `use_ssl` (decoded), `addressing_style`, `prefix_originals`, `prefix_markdown`). If code reads a key, the key EXISTS in this yaml — code never `.get()`s around a missing key.
- Limits/tuning live under a named section (`core_lib.limits.max_upload_bytes`) — sourced from env like everything else.

### 3.2 Search path plugin + `__init__.py`

```python
# hydra_plugins/foo_core_lib/foo_core_lib_searchpath.py
from hydra.plugins.search_path_plugin import SearchPathPlugin
from hydra.core.config_search_path import ConfigSearchPath


class FooCoreLibSearchPathPlugin(SearchPathPlugin):
    def manipulate_search_path(self, search_path: ConfigSearchPath) -> None:
        assert isinstance(search_path, ConfigSearchPath)
        search_path.append("foo_core_lib", "pkg://foo_core_lib.config")
```

- `foo_core_lib/config/__init__.py` MUST exist (empty). Without it `pkg://foo_core_lib.config` is not an importable package in some environments and every compose that lists `- foo_core_lib` dies with `MissingConfigException: Could not load 'foo_core_lib'`. Most reference libs ship it; two were missing it and it cost a debugging session.
- `hydra_plugins/foo_core_lib/__init__.py` is also an empty required file.

### 3.3 Repo-root `core_lib_config.yaml` (install/CLI compose — only for libs with something to install)

```yaml
defaults:
  - _self_
  - core_lib
  - foo_core_lib

core_lib_module: foo_core_lib

hydra:
  run:
    dir: .
```

**(divergence: some older root copies omit `_self_`, and one omits the `hydra:` block — that is the old shape. Match the canonical block and always include `_self_`.)** Optionally ship an install entrypoint like an older lib’s `app_workflow_core_lib_install.py`:

```python
@hydra.main(config_name='core_lib_config', version_base='1.1')
def main(cfg):
    FooCoreLib.install(cfg)
```

### 3.4 Composition rules that bite

- **NEVER compose another repo's config group in your defaults list** (`- other_core_lib`). Resolving `pkg://other_core_lib.config` from a sibling repo fails in some environments with `Could not load 'other_core_lib'`. If your lib composes another CoreLib and needs a section of its config (e.g. one lib needs another's `core_lib.<section>`), provide that section INLINE in your own yaml (and in the test `config.yaml` under `_self_`).
- **A host app (the Flask or worker repo, not a lib) lists every core lib it builds, and every lib those build, flat in its `config/app_config.yaml` defaults, its own lib last** (operator rule; `ob-love-admin-backend` is the reference). Never a config group of libraries: Hydra drops a group with one `~` override but not a plain entry, so tests needing fewer libraries get their own `tests/data/config/config.yaml`.
- **A lib's settings sit under its own `core_lib.<lib>` section, never a global node** (`keycloak:`, `solr:`). Hydra merges same-named nodes of every composed lib key by key, so one lib silently reads another's values: the internal admin keeps its realm at `core_lib.admin_admin_core_lib.keycloak`, because admin_core_lib's global `keycloak` is the customer realm.
- When a compose file mixes a `defaults:` list with inline keys, the defaults list must contain `_self_` (otherwise hydra warns and the merge order is unspecified).
- The base `core_lib` group defines `core_lib.cache.memcached.url.host` as `${oc.env:MEMCACHED_HOST}` with NO default. OmegaConf interpolation is LAZY, so merely composing `- core_lib` works without the variable (the older libs test suites prove it) — it explodes only when something actually RESOLVES that node (an older lib’s constructor does, eagerly). Set `MEMCACHED_HOST=localhost` in the test `.env` whenever your lib (or a composed sibling) might touch the cache section — it is a one-line insurance against an `InterpolationResolutionError` that appears only at first access.

## 4. Entities (`data_layers/data/db/entities/thing.py`)

```python
import enum

from sqlalchemy import Column, VARCHAR, INTEGER, ForeignKey, JSON, Index

from core_lib.data_layers.data.db.sqlalchemy.base import Base
from core_lib.data_layers.data.db.sqlalchemy.mixins.soft_delete_mixin import SoftDeleteMixin
from core_lib.data_layers.data.db.sqlalchemy.types.int_enum import IntEnum


class Thing(Base, SoftDeleteMixin):

    __tablename__ = 'thing'

    INDEX_WORKSPACE_ID = 'ix_thing_workspace_id'
    INDEX_WORKSPACE_NAME = 'ix_thing_workspace_name'

    class ThingKind(enum.Enum):
        ALPHA = 1        # IntEnum-column enum values MUST start at 1 — never 0 (see §12)
        BETA = 2

    id = Column(INTEGER, primary_key=True, autoincrement=True)
    workspace_id = Column(INTEGER, ForeignKey('workspace.id'), nullable=False)
    name = Column(VARCHAR(length=255), nullable=False)
    kind = Column(IntEnum(ThingKind), nullable=False)
    position = Column(INTEGER, nullable=False, default=0, server_default='0')

    __table_args__ = (
        Index(INDEX_WORKSPACE_ID, 'workspace_id', unique=False),
        Index(INDEX_WORKSPACE_NAME, 'workspace_id', 'name', unique=False),
    )
```

Rules, each load-bearing:

- **Inside the entity class body, `Index` columns are STRING literals** (`'workspace_id'`), exactly as above and in every real entity — at class-body time `.key` on a just-declared Column is not usable. The `Entity.col.key` referencing style belongs to MIGRATIONS and query/service code (§11.3), not to `__table_args__`. A unique key on a token-mixin entity looks like: `Index(INDEX_DOCUMENT_USER, 'document_id', 'user_id', 'deleted_at_token', unique=True)` with `INDEX_DOCUMENT_USER = 'uq_document_collaborator_doc_user'`.
- **A unique key is `Index(NAME, 'col_a', 'col_b', unique=True)`, never `UniqueConstraint`** (`op.create_index(..., unique=True)` in the migration), as every entity in the older libs declares it. The database enforces both the same way, but an index changes with a plain drop and create on every database, while SQLite cannot alter a constraint without batch mode.
- **Mixin choice decides the DataAccess base** (§5). `SoftDeleteMixin` gives `created_at`/`updated_at`/`deleted_at` (all Python-side `default=`, no `server_default`, forced to the end of the table via `_creation_order`). `SoftDeleteTokenMixin` adds ONLY `deleted_at_token` (Integer, default 0) — **an entity used with `CRUDSoftDeleteWithTokenDataAccess` needs BOTH mixins** (`class X(Base, SoftDeleteMixin, SoftDeleteTokenMixin)`), because the token delete stamps both `deleted_at` and `deleted_at_token`.
- **Use the token mixin whenever the table carries a UNIQUE index over business columns.** The live-row marker is `deleted_at_token == 0`, so the unique index is declared over `(business_cols..., deleted_at_token)` — a soft-deleted row (token = deletion epoch) no longer collides with a re-created live row. **(divergence: the current convention’s `Workspace` has a unique `project_id` index with only `SoftDeleteMixin` — a delete-then-recreate on the same project collides with the dead row. Known latent gap; do not copy it into a new entity.)**
- **The token is the deletion's epoch SECOND, so the same business key soft-deleted twice within one second collides with its own dead row** on the unique index. A save of a whole list therefore never deletes every row and inserts the list again: it adds the new keys, soft-deletes the ones left out and updates the kept ones in place.
- **Every index, unique or not, gets a class-constant name** referenced from `__table_args__` AND from the migration — the name exists in exactly one place.
- **No database schema of its own.** The tables sit in the host's default schema, beside the host's own — never `{'schema': ...}` in `__table_args__`. Every core-lib entity shares `Base.metadata`, so a host's `create_all` (`create_db: true`) would fail on a schema that does not exist yet, and the lib would need a `CREATE SCHEMA` hook, schema-wide grants and search-path caveats that no other lib has. Instead, prefix a table name with the library's name when the bare name could clash with a host's table (`foo_event`, never `event`; indexes `ix_foo_event_*`), and name the module and the class after the table (`foo_event.py`, `FooEvent`).
- **Any column with a `server_default` MUST also carry the matching Python `default=`** (`default=0, server_default='0'`). With only `server_default`, a freshly inserted ORM row holds `None` for the column until re-fetched — which surfaces as `None` through `@ResultToDict` and as `DetachedInstanceError` under lazy refresh. This was a real bug that hand-written fake-DA tests hid and the real composed stack exposed.
- VARCHAR lengths are always explicit (`VARCHAR(length=255)`, names get 512, keys/paths get 1024). Free text is `Text`. Dict payloads are `JSON` columns named `meta_data` (not `metadata` — that name collides with SQLAlchemy).
- **An option chosen when a row is created is stored in that row's `meta_data` (operator)**, under a key from one enum. A row with no value reads as the safe behaviour, so old rows need no backfill; match the value that changes the behaviour (`is False`), never its absence. One Service method answers it, and every read the option changes asks that method: find them all in the change that adds the option.
- **Don't add a database call for another column of a row you already read (operator: "why we need another db call").** An "exists" read that a second question needs more from becomes one cached read returning the columns both need, and the Service answers each question from it. A rule over a `meta_data` value is then one Python function, not a JSON filter repeated per query. When "no row" is a common answer, return a list: `@Cache` stores an empty list and never `None`.
- **A pending row that later creates another (a request awaiting approval) carries the option to it (operator).** Store it on the pending row's `meta_data` under the same key, built and validated by the same Service method, and pass the stored value when creating the other row. Until that row exists, reads follow the pending row; a rejected or removed one reads as the safe behaviour. Every flow that creates the row is such a read and write too.
- FKs whose child rows must die with the parent declare it in the schema: `ForeignKey('document.id', ondelete='CASCADE')` (collaborators/favorites die with their document — `empty_trash` relies on it).
- **An enum a table uses is NESTED inside its entity class and read as `Thing.ThingKind`**, never declared at module level beside it; every entity in the older libs does this. Name it for what it holds (`ThingKind`, `ThingStatus`), not a bare `Kind`/`Status`: a host that publishes enums by class name would get two `status` keys.
- **No `__mapper_args__` on an entity, `eager_defaults` included.** SQLAlchemy 2.0 (the pinned version) already reads server-generated values back on INSERT, and no core-lib entity sets mapper options. This rule and the nested-enum rule above are checked in SOURCE by a test — an `ast` walk over `entities/` with a planted-offender case — because the enum rule, written down alone, was broken anyway.
- Derive enum-based strings from the member NAME, not the value: a file extension is `f'.{kind.name.lower()}'` — using `.value` after an IntEnum conversion produced the literal extension `.1` in production code. Real bug.

### 4.0 An entity is where agnosticism is usually lost

The agnosticism rules at the top of this document are enforced or broken HERE, because an entity is where a vocabulary gets written down and a schema is the hardest thing to walk back. Two forms, both of which pass the brand-name check:

**A column whose MEANING is the host's is an opaque scalar. Store it; never read it.**

```python
cadence = Column(IntEnum(Cadence))    # ⛔ WEEKLY/MONTHLY/QUARTERLY — one product's schedule
cadence = Column(INTEGER)             # ✅ opaque; the host defines the value AND owns the scheduling
```

The enum version forces every host onto the three intervals whoever wrote it happened to need, and the moment the library owns those members something will eventually branch on them. Take the value, persist it, hand it back. Say so in the docstring — *"`cadence` is OPAQUE to this library. The host defines the meaning of the value and owns all scheduling; nothing here reads it or branches on it. Do not add logic keyed on its value, and do not reintroduce an enum."* — because the next author's instinct is to "improve" the INTEGER into an enum. **The check: `grep -rn "<column>" ` outside the entity and the migration returns only the create/read payload, never a comparison.**

An enum is right when the LIBRARY branches on the member (`ScoringMode.WEIGHTED_AVG` selects an algorithm this library implements). It is wrong when the library only stores and returns it.

**An enum the library does branch on still must not carry one product's vocabulary.** Name members for the mechanism, not for the instance that prompted them: `Measures.STATE`/`TRAIT` is a property of assessments in general; a member named after one questionnaire's category is that questionnaire leaking into the schema. Ask of every member: would a completely different customer's instrument use this word? If it names *their* thing rather than *a kind of* thing, it belongs in the host's data — a row they store — not in a class here.

Both are the "library is the TOOL, never an instance of it" rule applied to a schema. Neither contains a product name, so only the SECOND litmus question catches them.

### 4.1 Non-persisted data types live in `data_layers/data/data_types/`, NOT in `service/`

First reach for an ENTITY — most "result"/"input"/"node" types are one already, and a dataclass mirroring an entity field-for-field is the duplication rule at the top of this section. But some data genuinely has no table: what a pure engine returns, an aggregate of several entity lists plus computed fields, one validation error. Those are still **data**, and `data_layers/data/` is the data layer:

```
data_layers/
  data/
    data_types/
      __init__.py
      assessment_result.py      # @dataclass AssessmentResult  — what score() returns
      compare_result.py         # @dataclass CompareResult     — one finding
  service/
    scorer_service.py           # the LOGIC that produces them
```

`service/` holds services and the pure engines they call — behaviour, not type declarations. A `@dataclass` under `service/` is a data type filed under the logic layer; move it. The check: **`grep -rn "@dataclass" data_layers/service/` returns nothing.**

- One class per file, file named after the class in snake_case — same rule as entities.
- Dependency direction is one-way: a data type may import entities and other data types, **never a service, DataAccess or engine.** That is what keeps it importable from any layer without a cycle.
- The folder is conditional — a lib whose services only ever return entities doesn't create it.
- Related exception (§A2): a *spec* — a frozen-dataclass DSL a consumer module reads as configuration — stays owned by that consumer module. `data_types/` is for types that flow through the layers, not for a module's private authoring DSL.
- **`error_handling/` beats `data_types/`** — anything error-shaped goes there even when it is a plain `@dataclass` (§4.2). "It is a dataclass, not an exception" is not the test; what the type IS, is.

### 4.2 Everything error-shaped lives in `error_handling/`, one class per file

`core_lib/error_handling/` is the pattern — `status_code_exception.py`, `core_lib_init_exception.py`, one class per file named after the class. Copy that shape; there is no `errors.py` grab-bag. **The check: `grep -c "^class " error_handling/*.py` prints `1` for every file.**

The scope is "error-shaped", not "is an exception". A `ValidationError(code, message)` that `validate()` RETURNS in a list and never raises still lives here, because it is the library's error vocabulary and is exactly what the matching exception carries (`AssessmentValidationError.errors` is a `List[ValidationError]`). Filing it under `data_types/` splits one concept across two packages and hides that the pair belongs together.

Every exception lives in `<name>_core_lib/error_handling/` and subclasses a lib base which subclasses core-lib's `StatusCodeException`, with the status as a **class attribute, never a constructor argument**, and **always an `HTTPStatus` member** (`HTTPStatus.BAD_GATEWAY` — never `502`, never `None`):

```python
from http import HTTPStatus

class FooError(StatusCodeException):
    STATUS_CODE = HTTPStatus.INTERNAL_SERVER_ERROR   # never None; every subclass declares its own
    def __init__(self, *args):
        super().__init__(self.STATUS_CODE, *args)
```

- A host maps any of them by reading `error.status_code`, without importing your classes. A bare `Exception` forces every consumer to keep its own mapping table in step with your package.
- Each subclass names ONE situation that always means the same thing to a client, so the code belongs to the class and no raise site can get it wrong.
- Every subclass declares its own `STATUS_CODE` in its class body: inheriting the base's 500 or a sibling's code reports an error as something it is not. The package-walking test asserts `'STATUS_CODE' in vars(error_class)`.
- The docstring says WHY that status (422 = well-formed but unprocessable content, the client shows it to the author; 409 = the request is fine, the STORED state forbids it), which is the part a reviewer cannot re-derive.
- Test by WALKING the package (`pkgutil.iter_modules`), not by scanning one namespace — one class per file means a new error is a new module, and a module nothing imports yet would be invisible.
- **Keep the set small.** A new class is justified only when a caller catches it BY TYPE or a host must answer it with a different status; otherwise raise the nearest existing class with a clear message. A bad argument or constructor/config value is a plain `ValueError`, not a class. Never wrap a third-party exception in a class of your own just to re-raise it — let it propagate (name it in the docstring) and translate it only where a caller decides what it means.

Full recipe, the status-choice table and the test: [`skills/core-lib-error-handling/SKILL.md`](skills/core-lib-error-handling/SKILL.md).

### 4.3 A column name is NEVER a string literal — anywhere, in any container

The entity owns the name. Every other mention reads it back with `Entity.column.key`, so a rename either propagates or fails at import. This is stated elsewhere for queries (§5) and for dict reads (§13) — but the rule is **not** scoped to those. It covers every form a name can take:

```python
# ⛔ every one of these is the same bug
_NOT_IN_A_TEMPLATE = frozenset({'id', 'project_id', 'published_at'})   # a set
_VERSION_FIELD = 'version'                                            # a constant
SORT_COLUMNS = ('created_at', 'name')                                 # a tuple
if key == 'assessment_id': ...                                        # a comparison
payload.pop('deleted_at', None)                                       # an argument

# ✅
_NOT_IN_A_TEMPLATE = frozenset({
    Assessment.id.key, Assessment.project_id.key, Assessment.published_at.key,
})
```

**Why a set of names is the WORST place to write them as literals.** A stale literal in a query usually explodes — SQLAlchemy raises on an unknown attribute. A stale literal in a *filter set* does nothing at all: the name simply stops matching, so the column is no longer excluded. In the real case that prompted this rule, `_NOT_IN_A_TEMPLATE` listed the bookkeeping columns to strip out of a shared catalogue blob; renaming any of them would have silently started shipping a tenant's `project_id` inside every host's template. The rename compiles, the suite stays green, and the leak is invisible.

Which entity to name when several share a column: the one whose row you are actually describing. `id`, `created_at`, `updated_at`, `deleted_at` and `deleted_at_token` come from the base and the mixins, so any entity in the set can stand for all of them — say so in a comment. A column only a CHILD has (`assessment_id`) must be named off that child, not off the parent.

**The two exceptions, and only these two:**

- **Entity declarations.** A column's own name in `Column(...)`, and the strings inside `__table_args__` (`Index('...', 'workspace_id')`) — at class-body time `.key` on a just-declared Column is not usable, and these DECLARE the name rather than reference it (§4).
- **Migrations.** They pin historical DDL and must not drift with the entity (§11.3).

**Test it by walking the library's own AST** — a grep cannot tell a column name from any other string, and the rule is unenforceable by review alone once names appear in sets and constants:

```python
columns = {c.key for entity in every_entity() for c in entity.__table__.columns}
for path in library_sources():          # excluding entities/ and migrations/
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Constant) and node.value in columns:
            offenders.append(...)
```

Pair it with a "would this catch a planted literal?" test, or an empty offender list silently means the walk stopped working.

## 5. DataAccess (`data_layers/data_access/thing_data_access.py`)

**MUST subclass a core-lib CRUD base. Hand-rolled `session.add()` / `session.flush()` / bespoke get/update/delete loops are rejected in review.** Pick by delete semantics — note the module FILENAMES are not guessable from the class names:

| Base class | import from | get filter | delete does | use when |
|---|---|---|---|---|
| `CRUDDataAccess` | `core_lib.data_layers.data_access.db.crud.crud_data_access` | `id` (404 if missing) | HARD delete, returns rowcount | rows may really vanish |
| `CRUDSoftDeleteDataAccess` | `core_lib.data_layers.data_access.db.crud.crud_soft_data_access` | `id AND deleted_at IS NULL` | stamps `deleted_at=utcnow()`, returns rowcount | normal soft delete |
| `CRUDSoftDeleteWithTokenDataAccess` | `core_lib.data_layers.data_access.db.crud.crud_soft_delete_token_data_access` | `id AND deleted_at_token == 0` | stamps `deleted_at` + `deleted_at_token=epoch`, returns rowcount | soft delete + unique indexes |

Canonical shape (the current convention’s `WorkspaceDataAccess`) with the exact imports:

```python
from core_lib.connection.sql_alchemy_connection_factory import SqlAlchemyConnectionFactory
from core_lib.data_layers.data_access.db.crud.crud import CRUD
from core_lib.data_layers.data_access.db.crud.crud_soft_data_access import CRUDSoftDeleteDataAccess
from core_lib.rule_validator.rule_validator import RuleValidator, ValueRuleValidator

from foo_core_lib.data_layers.data.db.entities.workspace import Workspace

allowed_update_types = [
    ValueRuleValidator(Workspace.project_id.key, int),
    ValueRuleValidator(
        Workspace.name.key,
        str,
        custom_validator=lambda v: bool(v) and len(v) <= 255,
    ),
]
rule_validator = RuleValidator(allowed_update_types)


class WorkspaceDataAccess(CRUDSoftDeleteDataAccess):

    def __init__(self, db: SqlAlchemyConnectionFactory):
        CRUD.__init__(self, Workspace, db, rule_validator)
```

That is the WHOLE class — domain queries aside, there is nothing else to write. **There is no `create`.** See §5.1.

Rules:

- The `rule_validator` (module-level, next to the class) is the allow-list: one `ValueRuleValidator(Entity.col.key, type, custom_validator=...)` per column. Anything not listed is rejected under strict mode with `PermissionError` (§12 for exact semantics).
- **Do not override `create`** — §5.1. `CRUD.create(data: dict)` plus the `rule_validator` above already IS the write API.
- **Never `session.commit()` or `session.flush()` in a DataAccess.** `SqlAlchemyConnection` commits and flushes when the `with self._db.get()` block exits (rollback on an exception), on a session with `expire_on_commit=False`, so a written entity keeps its generated id. Inside `@Transaction()` the block's exit flushes, and the commit waits for the transaction (§6, §12). A service that needs the stored row reads it back through its cached `get` after the write — never by flushing early.
- `update` overrides guard immutable columns (strip `project_id`/FKs from the payload) before `super().update(id, data)`.
- Domain queries (`get_by_project`, `full_text_search`, `list_trash`, `search_by_name`, …) live on the DataAccess, written in the query-builder style the other DAs use (`session.query(Entity).filter(...).all()` chains). Do NOT refactor an existing DA's access pattern to a different style — that exact change was rejected in review.
- **A query for ids only returns them as a plain list, from the DataAccess itself (operator):** `return [row.id for row in result]` inside the `with` block, typed `-> list`. The Service returns that list as it is; it never loops over rows to pull the id out. This holds for ids only: any other result goes back as the query returned it, and `@ResultToDict()` on the Service converts it.
- A paged list is a `page(..., start_row, page_size)` and a `count(...)` built by one private query builder, one statement each, so the page and its total filter alike; the builder orders by the list's order and then a unique column, so a page boundary in a tie neither repeats nor skips a row. The Service keeps both uncached (§6).
- Normal update paths validate STRICT (the base's plain `validate_dict(data)` — unknown key raises `PermissionError`; tests rely on that). For a PARTIAL metadata-style bulk update where callers may pass a superset dict, use `self._rule_validator.validate_dict(data, strict_mode=False, strict_output=True)` (unknown keys silently DROPPED) and `session.query(...).update(validated, synchronize_session=False)` — `synchronize_session=False` avoids `InvalidRequestError: Invalid expression type` on bulk updates. Library uses the strict form on 2 of 3 update paths and the lenient form only on `DocumentDataAccess.update_metadata` — default to strict. **A hand-written bulk update validates the payload it WRITES, never the caller's dict:** build the update from a module constant of the columns it writes, then validate and write that. Strict-validating a host's whole row (sent back as it was read, `id` and timestamps included) refuses every call with `no ValueRuleValidator found for key: created_at` (package-core-lib's `update_multiple` shipped that way).
- Column references in queries/payloads are `Entity.col.key` / `Entity.col` — never string literals. Same for a name in ANY other position: a set, tuple, constant, comparison or argument (§4.3).
- Cross-entity guards live in module-level helpers inside the DA file (the current convention’s `_assert_collection_in_workspace(session, workspace_id, collection_id)` raising `StatusCodeException(404)`), called inside `create`/`update` before writing.
- Errors: DA-level argument guards raise `ValueError`; base-CRUD arg guards are bare `assert` (so `AssertionError`); "not found" on `get` is `StatusCodeException(404)` raised by the base's `@NotFoundErrorHandler()`; uniqueness violations bubble up as `sqlalchemy.exc.IntegrityError` for the service's `@DuplicateErrorHandler` to map.
- **A DataAccess knows only its own domain — never a feature built on top of it** (operator rule). A plain table's DA (a group and its memberships) holds no query that filters by, or joins for, a feature's rule (a sharing flag, who receives a share): it knows nothing of that feature. The feature's DA, which already knows both, holds those queries and may join the plain tables; its Service owns them and their cache. A query belongs to the DA of the most specific domain it uses.
- **A DB DataAccess is only ever called BY a Service.** Never from a host app, never from a test, never from another lib. (The backend adapter DA — storage — additionally gets its own mocked-client unit file; §13.3.)

### 5.1 Never override `create`. The base plus its RuleValidator IS the write API.

`CRUD.create(data: dict)` already validates through `self._rule_validator` and inserts. A subclass `create` can only do one of three things, and all three are wrong:

```python
# ⛔ ALL THREE ARE REJECTED
def create(self, project_id: int, name: str):
    if not (project_id and name):                    # (1) business logic in a DataAccess
        raise ValueError('create requires ...')
    return super().create(create_rule_validator.validate_dict({   # (2) a SECOND validator
        Workspace.project_id.key: project_id,        # (3) repacking args into the dict
        Workspace.name.key: name,                    #     the base already accepts
    }))
```

1. **Guarding arguments is business logic**, and business logic is the service's. A DataAccess does not check what it is handed — the RuleValidator does.
2. **A second `RuleValidator` beside the first has nowhere to be used.** `CRUD` takes exactly one, in `__init__`, and runs it on both write paths. A `create_rule_validator` can only run from inside an override — so it exists solely to justify the override.
3. **Repacking positional args into a dict** buys nothing: `create(data: dict)` took a dict already. It only means every call site has to be rewritten when a column is added.

The call site passes the whole payload, keyed by `Entity.col.key`:

```python
workspace = self._workspace_da.create({
    Workspace.project_id.key: project_id,
    Workspace.name.key: name,
})
```

**And do not write a create allow-list that restates the schema.** `ValueRuleValidator(Workspace.project_id.key, int, nullable=False)` beside `Column(INTEGER, nullable=False)` is the same fact in two files that drift apart. The database enforces presence, nullability and length itself — a null identity column raises `IntegrityError` at flush, in sqlite as well as Postgres. Declare in the RuleValidator only what the schema **cannot** express: a Python type a permissive DB would coerce, or a `custom_validator` encoding a rule no column type carries.

**Know what create does NOT check.** The two paths differ, and the difference decides what belongs in the list:

```
update(id, data)  -> validate_dict(data)                     strict:     unknown key raises
create(data)      -> validate_dict(data, strict_mode=False)  NOT strict: unknown key passes through
```

So on an append-only table, an allow-list left empty to mean "nothing may ever be updated" also means **create validates nothing at all** — every value reaches its column unchecked on the one path that table actually uses. One list serves both paths; write the columns into it and let immutability be a property of the service surface (no service method issues that update) rather than of an empty list. Assert that with a test over the public API, not by overriding `update` to raise — that is business logic in a DataAccess again.

### 5.2 A JSON column with constant keys gets a CONTENT rule — shared with the Service, never copied

`ValueRuleValidator(Thing.options.key, list)` checks the container and nothing inside it. And core-lib's type check is written `elif value and not isinstance(...)`, so a **falsy** value (`{}`, `[]`, `0`, `''`) skips even that. If the column's contents have keys the entity declares (`KEY_*` / `PARAM_*` constants, or the entity's own column names in a stored template), a typo'd key is silently dropped and nothing ever notices.

Give it a `custom_validator` — core-lib runs that on **every** value, falsy included, and requires it to return exactly `True`:

```python
ValueRuleValidator(Thing.options.key, list,
                   custom_validator=lambda options: not thing_option_errors(options))
```

**The rule must be the SAME function the Service's validation calls, not a copy of it.** core-lib re-raises a custom validator's refusal as an opaque `PermissionError`. If the Service's `validate()` and the DataAccess ever disagree, an author's typo surfaces as a 500 from inside the write instead of a 422 naming the field. Write the rule once, returning a list of the library's `ValidationError`s; the Service reports the list, the DataAccess refuses a non-empty one.

- **It lives at the library root** (`foo_core_lib/helpers.py`) — a DataAccess may not import from `service/`.
- **It checks only what needs no context.** A custom validator sees the column's value, never the row. Anything that depends on another column (a rule's *type* deciding which param it needs) stays in the Service.
- **Keep one table** mapping each constant-keyed JSON column to its rule, and a test that enumerates every JSON column in the entities and fails on one nobody classified. A column that is genuinely free-form (a host's raw answer) is listed as such, deliberately — the test forces the decision rather than leaving it to memory.
- Assert the invariant end to end: a bad value through the **public** write path returns the validation error, never `PermissionError`.

### 5.3 A list asks for the kind it wants — never excludes the kinds it does not

When rows of one table serve several purposes (chats between users, between users and staff, between staff), the table carries the row's **kind** (a key in its JSON `meta_data`, valued from an enum), and a list filters on a **positive match** of the kind it wants. A filter that excludes the other kinds breaks the day a new kind is added, and needs a filter parameter in the library just to say "not this".

- The kind is written wherever a row is created, in the one place that owns that purpose.
- Rows that already exist get their kind from a data migration, derived from what identifies them (the migration reads the row, never the caller's wishes). It merges into the JSON and treats NULL as `{}`, and leaves the key alone when it is already set, so it is idempotent.
- A list that must hold everything a host has (a colleague list) is returned whole by the service, which walks the library's pages itself; the host's screen does not page what it can fetch at once.

## 6. Services (`data_layers/service/thing_service.py`)

Every service SUBCLASSES the core-lib base: `from core_lib.data_layers.service.service import Service` → `class ThingService(Service):` — all reference services do. Stateless. `__init__(self, thing_da: ThingDataAccess, ...)` stores `self._thing_da` plus any sibling services it depends on (services may depend on services; they never reach into a sibling's DA).

Decorator stacks — copy these orders exactly (the current convention’s `WorkspaceService`/`DocumentService`):

```python
CACHE_KEY_THING = 'foo_thing_{thing_id}'

@ResultToDict()                      # create: dict out; 409 mapping under it
@DuplicateErrorHandler()
def create(self, project_id: int, name: str): ...

@Cache(CACHE_KEY_THING, handler_name=FOO_CORE_LIB_CACHE)      # read: cache outermost,
@ResultToDict()                                               # dict conversion inside
def get(self, thing_id: int):
    try:
        return self._thing_da.get(thing_id)
    except StatusCodeException:
        return None                  # service swallows the DA's 404 into None

@Cache(CACHE_KEY_THING, handler_name=FOO_CORE_LIB_CACHE, invalidate=True)   # writes evict
def update(self, thing_id: int, data: dict):
    return self._thing_da.update(thing_id, data)

@ResultToDict()                      # paged / open-ended search: no cache, just dicts
def list(self, project_id: int, limit: int = 100, offset: int = 0): ...
```

Rules:

- `@Cache(...)` outermost on cached reads so a cache hit skips `@ResultToDict` and the DA entirely; `@ResultToDict()` outermost on `create` so the 409 from `@DuplicateErrorHandler` propagates before dict conversion. Write methods carry `@Cache(..., invalidate=True)` — the decorator runs the function FIRST, then deletes the key (and does not delete if the function raises).
- **Cache every read whose key bounds its result, and invalidate on every write the code makes (operator rule).** A by-id `get` and a per-tenant or per-parent list are cached; only a paged read or one keyed by an open-ended filter stays uncached. Every write the library makes clears every key it changes, for every tenant or parent the change reaches (a row listed under several tenants clears each one's list), through one invalidation method the writers share. Data changed outside the library (inserted or edited by hand in the database) is cleared by hand by the operator: that is never a reason to leave a read uncached, and never a reason to assume a write path exists.
- **How many is its own cached count, never the length of a fetched list (operator).** A screen that shows only a number (a tab not opened yet) gets a `count`: one `.count()` in the DataAccess over the list's private query builder, cached under its own key by the parent id and cleared by every write that clears the list. The host's record route sends the numbers; each list is loaded when its screen opens.
- **The cache is JSON (memcached, redis): a dict's int keys come back as strings.** A read that returns `{int id: ...}` caches the rows (`@Cache` over `@ResultToDict` on a private method) and builds the dict after the cache, or every lookup by int misses on a cache hit while the cold call works.
- **A cache key never carries a version (operator, strict).** No `_v2`, and no key change when an entity gains a column or a migration rewrites cached rows, even for a whole row cached with no expiry: the operator always flushes the cache. Write no fallback or test for a record cached by an earlier release, and don't raise it as a review finding.
- **A whole row cached with no expiry (`@Cache` without `expire` never expires) has a version in its key, and the change that adds a column to its entity, or a migration rewriting its stored rows, bumps it** (`get_organization_v5_{organization_id}`). Otherwise the deploy keeps serving the previous release's records: a reader of the new column raises `KeyError`, and a write that merges into the stale record writes it back over the migrated row. The regression test serves a record under the previous key and expects the new one (objective_love's `tests/test_organization.py`, `_serve_records_cached_without`).
- A write that must also evict a key templated on DIFFERENT params uses the empty-body eviction-hook pattern: a private method decorated `@Cache(OTHER_KEY, handler_name=..., invalidate=True)` whose body is `pass`; the real write calls it with the params that fill the template (the current convention’s `_invalidate_project_mapping(project_id)` called by `delete`).
- **Tenant-boundary discipline:** the external tenant key (`project_id`) is translated to the internal row key (`workspace_id`) in exactly one place — a `resolve_<x>_id(project_id)` (cached read that raises a domain `LookupError` subclass when absent) and/or an idempotent `ensure_<x>(project_id, ...)` get-or-create that recovers from a concurrent-create 409 by re-reading. Every other service method takes `project_id`, resolves it internally, and scopes ALL queries by the internal id — a cross-tenant call is a 0-rowcount/`None`/404, never a leak.
- **A public method that takes a row id also takes the tenant key** (`cancel(appointment_id, project_id)`) and treats another tenant's row as absent — a primary key is not authority to read or write. The tell is a public method whose only argument is an id.
- **Tuning values are module constants, not config** (`CONNECT_STATE_TTL_SECONDS = 600`) until a host asks to change one. Config holds what differs per deployment: credentials, endpoints, host wording (required, no default — see "this library is AGNOSTIC").
- **The value most callers pass is the parameter's default; a caller passes it only when it differs** (operator): a call repeating the usual value is duplication. Host-specific values keep no default ("this library is AGNOSTIC").
- Missing required args raise `ValueError` at the top of the method. **core-lib only answers True or False (`is_positive_int`, `is_blank` in `core_lib.helpers.validation`); each lib raises on its own (operator).** Argument guards that several services share live together in ONE `<topic>_helper.py` (`argument_helper.py`: `raise_if_not_positive_int`, `to_naive_utc`, …) — never one function per file, never a bare `helper.py`. Mutations return the affected rowcount so a caller can detect a no-op (missing row / cross-tenant) without an extra read. Getters return `None` for absent (swallowing the DA's 404); "payload builder" methods that must exist raise `StatusCodeException(HTTPStatus.NOT_FOUND, ...)` themselves.
- **Let the database refuse what it can: no Service pre-check repeats a constraint.** A create whose duplicate is an error does not look the row up first: the unique index raises and `@DuplicateErrorHandler()` on the Service's `create` answers 409, while the read adds a query and a race window for nothing (`if existing: update else: create` is for an upsert only). Likewise a by-id write does not `get` the row first to raise 404: it is the DataAccess `update` under `@Cache(..., invalidate=True)`, as in the template above. The same holds for an external API that refuses a duplicate (an identity provider answering 409 for an existing account): call the create, catch only that one status as the answer, and let every other error propagate. A setting the external system already holds (an identity provider's link lifespan) is set there, not sent from code (operator).
- **A request writing one row per item (a list of ids) checks every item first, and one failing check refuses the whole request; a row the database refuses alone (409 duplicate, 423 locked) is caught per item and reported, and the rest are still written.** Catch only those statuses, let every other error out, and answer a dataclass naming what was written and what was refused. No `@Transaction()` around such a loop: a caught `IntegrityError` leaves the transaction failed, and every item after it would be lost.
- **A delete that records the row it removes (a history row, an event, a log item) reads it through the cached `get` BEFORE the delete**, under `@Cache(..., invalidate=True)`: a soft-deleted row no longer reads, and `get` 404s an absent id before anything is written.
- **A cleanup deletes only what is still open (operator).** When what some rows stood on ends (a grant, a link, a parent), delete the ones still pending; a decided row stays as it was left, exactly as the user's own delete refuses it. An automatic path never removes more than the manual one may.
- **A Service takes enum members, never their ints.** A parameter typed `Thing.ThingKind` receives the member. Converting a request's int into it is the host's job at its own boundary, so the Service neither converts nor re-checks it; an int or a wrong value fails in the DataAccess's `RuleValidator`.
- **A row's PARENT can be soft-deleted too, and that is still an absence.** Swallowing the 404 on the row you asked for is only half of it: a read that walks stored children and resolves each one's parent hits rows whose parent went away after they were written, and it must skip rather than raise. Get this wrong on ONE method and the surface becomes incoherent — in the case that prompted this rule, `history`, `scores`, `latest_per_scale` and `compare_pair` all returned empty on a soft-deleted parent while `result_for` raised a `ValueError` from a PURE ENGINE's argument guard, so the caller got an error naming a parameter rather than the record. Swallow only 404 (a helper like `row_or_none(get, row_id)` at the library root, since a DataAccess needs it too) — catching the base `StatusCodeException` turns a 409 into a silent "not found".
- Services return plain dicts (via `@ResultToDict`) — a host app or test reads fields as `row[Thing.name.key]`. Enum columns arrive as their INT VALUE, datetimes as epoch floats (§12).
- Pure derivations (key builders, slugs, content types) are module-level `_helpers` at the bottom of the service file — testable without the CoreLib.
- Batch loops that delete/purge use a module-level batch constant (`EMPTY_TRASH_BATCH = 10_000`) so tests can patch the MODULE GLOBAL (allowed) instead of internals (forbidden).
- **A write spanning tables, or a check-then-write behind a guard, is ONE `@Transaction()` on the Service method** (`core_lib.connection.transaction_decorator`), placed under every decorator that must see its commit and above any that turns a result into an error (each order pinned by `tests/test_transaction_decorator.py`): under `@DuplicateErrorHandler()` (above it, a duplicate found at commit escapes as a raw `IntegrityError`), under `@Observe` (above it, listeners hear of a write before it commits, even one then lost), under a cached read's `@Cache` (above it, the cache is never used) and `@Cache(..., invalidate=True)` (either order waits for the commit), and under `@staticmethod` / `@classmethod`; but above `@NotFoundErrorHandler()`, so a 404 rolls the write back instead of arriving after it committed. Every DataAccess call inside it joins one session — a DataAccess in another lib on the same database too (a lib on its own database login, §3.1, is a second connection: §12). Each `with self._db.get()` block ends with a flush, so the id is set when `create` returns and a child row takes the parent's id directly; the return commits once, an exception rolls back. **A DataAccess never takes a `session` parameter** and never grows `transaction()` / `*_in_transaction` methods: it is written exactly as outside a transaction. A row lock is an ordinary DataAccess read (`SET LOCAL lock_timeout = '5s'`, then `session.get(Entity, id, with_for_update=True)`) called inside the transaction, held until the commit — without it two concurrent calls both pass a "field still empty" / "not answered yet" check and both write. `FOR UPDATE` is a no-op on sqlite — a lib relying on it tests on Postgres (§13.2). A worker thread is not part of the transaction, and nothing is atomic across different connections (§12).
- **A guard over rows that do not exist yet (a list's order, the next number) cannot lock a row: it is a transaction advisory lock keyed by the parent id.** An ordinary DataAccess method sets `lock_timeout` (`set_config(..., true)`), then runs `pg_advisory_xact_lock(<the lib's lock id>, parent_id)`, and does nothing on sqlite, which has no advisory locks. Every write that changes those rows calls it first inside its `@Transaction()`, reads after it, and fires its events once the transaction ends; a lock wait past the timeout answers 409 through a handler above `@Transaction()`. **The lib owns its locks (operator): a host never takes, configures or handles one.** Reference: task-core-lib's board lock.
- **A date that anchors a deadline or a retention period and cannot be corrected later is refused in the future and before the date it follows** (received → answered, detected → notified). A typo there silently moves a deadline, or keeps a row years past its period.

### 6.1 Every file in `service/` ends `_service.py` or `_helper.py`. Nothing else.

Open `data_layers/service/` and you should be able to tell, from the filenames alone, what each module is. Two suffixes, and only two:

| suffix | what it is |
|---|---|
| `thing_service.py` | a `Service` subclass — holds DataAccesses, decorated, part of the public surface |
| `thing_helper.py` | a pure engine or helper — module-level functions, no DataAccess, no I/O, called BY a service |

A bare noun — `comparer.py`, `validator.py`, `definition_loader.py` — tells a reader nothing about which of the two it is, and they had to open each file to find out. Rename to `comparer_helper.py`, `validator_helper.py`, `definition_loader_helper.py`. Keep the whole original name and append the suffix: `definition_loader_helper.py`, not `definition_helper.py` — a convention applied to two of three files is not a convention, and dropping a word to make it read better loses what the module actually is.

**The check: `ls data_layers/service/*.py` shows only `*_service.py` and `*_helper.py`** (plus `__init__.py`).

Corollaries, each of which sends a file OUT of this folder rather than renaming it:

- A `@dataclass` is neither — it is a data type (§4.1) or, if error-shaped, an error (§4.2).
- A helper several LIBS would want is not lib-local at all — check `core_lib` first (`skills/core-lib-reuse`).
- A cross-layer helper a DataAccess also needs goes at the LIBRARY ROOT (`foo_core_lib/helpers.py`), not here: importing it from `service/` would invert the layer dependency.
- Small pure derivations used by exactly one service (key builders, slugs) stay as module-level `_private` functions at the bottom of that service file — a `_helper.py` module is for a body of logic with its own name, not for two three-line functions.

Imports of a helper module are qualified — `import definition_loader_helper` then `definition_loader_helper.scale(...)` — not `from ... import scale`, because the bare names collide with the local variables these functions are usually assigned to.

### 6.2 A function that REPORTS problems may never raise on the input it judges

`validate()` returns a list of `ValidationError` (§4.2) and the caller turns a non-empty list into a 422. So anything it raises instead is a **500 naming no field** — and these functions are usually exposed precisely so an author can run them on a HALF-FINISHED object, which is the input most likely to break them.

Two shapes cause it, and both are guarded ONCE at the top of the module rather than re-checked per rule:

- **A value another rule already reported as missing.** A rule that reports `min` is absent and carries on leaves every later rule doing arithmetic against `None`. Guard the whole precondition (`_has_range()` checking BOTH bounds), not the one bound whose absence you happened to hit first.
- **A JSON column.** It holds a HOST-authored blob and can be a list, a dict, a string or null; every rule that walks it with `option.get(...)` is an `AttributeError` on a bare string and a `TypeError` on `None`. Report the SHAPE once as its own error code (`malformed_options`) and have the per-item rules skip a blob they cannot read. Do not "fix" it by summing with `or 0` — `'x' or 0` is `'x'`, and the sum raises anyway.

Do not paper over this by making callers catch. The check: feed `validate()` a half-declared object and every wrong-typed blob you can think of, and assert it RETURNS for each.

### 6.3 An invariant guarded on one write path is guarded on none

If two paths can set the same column, the bound belongs on both — a publish-time validator does not protect a submit-time path that writes the column directly. In the case that prompted this rule, the validator bounded a configured point value to the declared range, with its own message reading "nothing downstream bounds this"; a second path let a privileged caller supply the number directly, unbounded, and a typed `55` on a `1..5` range stored a normalized `1350`. The table was append-only, so nothing could correct it afterwards.

Ask it as a question, per invariant: **which paths can write this column, and does each one enforce it?** Being the privileged/trusted path is not an answer — a trusted caller still typos.

### 6.4 A list beside a create that routes reads through the create's routing

When a create takes what the caller knows (two users) and decides where the row goes (their relationship, else their connection), the list shown beside it takes the same inputs and calls the same private routing method, in the same Service. A list that reads only one of the places, or a host that decides again, never holds what the create just wrote. objective_love's `UserConversationDateService.create_confirmed_date` and `all_for_pair` both decide through `_get_couple_conversation_id`.

### 6.5 A second entry point to a flow calls the method that already runs it (operator)

A new caller of a flow that already exists (another screen sending a message into the conversation the Service finds by its subject, or creates when there is none) calls the same public Service method, its find-or-create included. Never a second copy of the flow, and never a host splitting it into "find the row, then write to it": two paths drift, and only one keeps the checks. When the new caller differs only in who receives it (an SMS to a matchmaker's contact phone, not the user's own phone), extract the shared step (the provider send) into a public method of the Service that has it, and let both callers use it; the new caller's Service resolves the recipient itself, never trusting one from the client.

### 6.6 A route calls one general function; a special kind is its own internal function (operator)

A read or write that serves every kind of a record has one public function with a general name, the only one the route
calls. What only one kind needs (a date's form, an assessment) is a private function named after that kind, which the
general one calls when the record is of it. Never a second route or public function per kind, never the kind in the
general function's name, never its steps written inline there. Reference: the admin backend's
`AdminFormService.get_filled_form`, which calls `_add_date_partner_form` for a date's form, as
`get_form_fields_by_unique_id` calls `_add_assessment_progress`.

```python
def get_filled_form(self, unique_id: str) -> dict:
    form = self.get_form_by_unique_id(unique_id, is_include_deleted=True)
    form_submission = self.get_form_submission_by_unique_id(unique_id)
    meta_data = form_submission[FormSubmission.meta_data.key] or {}
    if meta_data.get(FormSubmission.MetaDataFields.DATE_ITEM_ID.value):
        self._add_date_partner_form(form, form_submission)
    return form
```

## 7. Composition root (`foo_core_lib.py`)

```python
import inspect
import os

from omegaconf import DictConfig

from core_lib.alembic.alembic import Alembic
from core_lib.cache.cache_handler_ram import CacheHandlerRam
from core_lib.core_lib import CoreLib

from foo_core_lib.constants import FOO_CORE_LIB_CACHE
from foo_core_lib.data_layers.data_access.thing_data_access import ThingDataAccess
from foo_core_lib.data_layers.service.thing_service import ThingService


class FooCoreLib(CoreLib):
    def __init__(self, conf: DictConfig):
        super().__init__()
        self.config = conf

        if not CoreLib.cache_registry.get(FOO_CORE_LIB_CACHE):           # ALWAYS guarded
            CoreLib.cache_registry.register(FOO_CORE_LIB_CACHE, CacheHandlerRam())

        core_cfg = conf.core_lib
        db = CoreLib.connection_factory_registry.get_or_reg(core_cfg.data.sqlalchemy)

        self._thing_da = ThingDataAccess(db)
        self.thing = ThingService(self._thing_da)                        # public, singular

    @staticmethod
    def install(cfg: DictConfig):
        Alembic(os.path.dirname(inspect.getfile(FooCoreLib)), cfg).upgrade()

    @staticmethod
    def uninstall(cfg: DictConfig):
        Alembic(os.path.dirname(inspect.getfile(FooCoreLib)), cfg).downgrade()
```

- Note the Alembic import: **`from core_lib.alembic.alembic import Alembic`** — the class lives in the `alembic.alembic` module (`core_lib/alembic/__init__.py` is empty; the shorter path does not import).
- Order inside `__init__`: `super().__init__()` → `self.config = conf` → guarded registry registrations → connection factory → DAs → services (dependency order — a service that needs `self.workspace` is built after it).
- **DB connection via `CoreLib.connection_factory_registry.get_or_reg(core_cfg.data.sqlalchemy)`** — the registry dedupes on `_instance_key_`, so a host composing several core-libs over one database shares ONE engine, and the test helpers can reach that same engine. **Alembic is NOT part of that sharing** — `Alembic.__init__` builds its OWN engine directly from `core_lib.data.sqlalchemy.config.url`; what it shares with the factory is only the config PATH. (For sqlite `:memory:` that means two engines = two separate databases — exactly why an older lib’s test helper pre-creates tables on the FACTORY engine, §13.4.)
- **Every registry registration is guarded** (`if not CoreLib.cache_registry.get(KEY): register(...)`) — the registries are process-global and `DefaultRegistry.register` RAISES `ValueError` on a duplicate key, so an unguarded register makes the second CoreLib construction in a process (tests; multi-lib hosts) explode. **(divergence: an older lib registers unguarded — the bug pattern, not the convention.)**
- Cache handler choice: `CacheHandlerRam()` for a lib whose cache is per-process, or `instantiate_config(core_cfg.cache.foo)` / `CacheHandlerMemcached(build_url(**core_cfg.cache.foo.url))` when production needs a shared cache. Either way, registered under the ONE `FOO_CORE_LIB_CACHE` constant that every `@Cache(handler_name=...)` in the lib names.
- Composing another CoreLib: construct it with the SAME conf (`self.doc_to_markdown = DocToMarkdownCoreLib(conf)`), expose the piece services need as an attribute (`self.markdown_extractor = self.doc_to_markdown.document`), and pass that into your services. Host-extension hooks are explicit pass-through methods (`def register_extractor(self, extractor: Extractor): self.doc_to_markdown.document.register(extractor)`) — hosts never reach through the composition.
- `install`/`uninstall` staticmethods exactly as above (the `os.path.dirname(inspect.getfile(FooCoreLib))` argument is how Alembic finds `data_layers/data/db/migrations` — §11). Workflow additionally ships `downgrade(cfg)` → `.downgrade("-1")` (one step back) and `create_migration(cfg, name)` statics — copy those when the lib will evolve its schema.
- A stateless lib (no DB) is the same skeleton minus DB/DAs/migrations/`core_lib_config.yaml`: `EmailCoreLib` is `super().__init__()`, `self.config = conf`, `self.mail_client = instantiate_config(self.config.core_lib.email_core_lib.client)`, and public methods that delegate to the client. `DocToMarkdownCoreLib` reads its config directly with pure coercions (`float(...)`, `tuple(...)`) and exposes `self.document`.

## 8. Observers / events (when a host must react to what the lib does)

Follow the older libs exactly (three pieces + wiring):

1. `observer/foo_listener.py` — the ABC a HOST implements. **Every event is an `@abstractmethod` (operator)**, so a handler that misses or misspells one fails at once; a handler with nothing to do for an event writes `pass`:

```python
class FooListener(ABC):
    @abstractmethod
    def on_thing_due(self, thing_id: int, project_id: int):
        pass

    @abstractmethod
    def on_thing_created(self, thing: dict):
        pass

    @abstractmethod
    def on_thing_updated(self, thing: dict):
        pass
```

2. `observer/foo_observer_listener.py` — the adapter with the event-key constants:

```python
class FooObserverListener(ObserverListener):
    EVENT_THING_CREATED = 'EVENT_THING_CREATED'
    EVENT_THING_UPDATED = 'EVENT_THING_UPDATED'

    def __init__(self, foo_listener: FooListener):
        self._foo_listener = foo_listener

    def update(self, key: str, value):
        if key == self.EVENT_THING_CREATED:
            self._foo_listener.on_thing_created(value['thing'])
        elif key == self.EVENT_THING_UPDATED:
            self._foo_listener.on_thing_updated(value['thing'])
```

3. In the composition root: a private `Observer`, a GUARDED registry registration under `FOO_CORE_LIB_NAME`, and a typed attach method **named after the domain** (never shadow the base `CoreLib.attach_listener` — **divergence: an older lib shadows it; the older libs's `attach_task_listener`/`attach_workflow_listener` are the convention**):

```python
self._foo_observer = Observer()
if not CoreLib.observer_registry.get(FOO_CORE_LIB_NAME):
    CoreLib.observer_registry.register(FOO_CORE_LIB_NAME, self._foo_observer)

def attach_foo_listener(self, foo_listener: FooListener):
    self._foo_observer.attach(FooObserverListener(foo_listener))
```

4. Services FIRE events through empty `_fire_*` methods decorated with `@Observe` — the decorator does the dispatch, the body is `pass`:

```python
@Observe(event_key=FooObserverListener.EVENT_THING_CREATED, observer_name=FOO_CORE_LIB_NAME)
def _fire_on_thing_created(self, thing: dict):
    pass
```

Event payloads are the `@ResultToDict`-style dicts (a listener gets `thing[Thing.id.key]`, not an ORM row).

**Contract that bites:** `Observer.notify` catches, logs, and then RE-RAISES a listener's exception. `@Observe` fires AFTER the wrapped function body ran — so a host listener that throws makes the service method raise even though the DB write already committed. Listeners must be defensive (swallow their own errors) unless they intend to fail the service call.

**A decorator the lib ships for HOSTS to put on their own functions gets its validation from the function it wraps**, never from a copy in the decorator ("Every decorator is a thin wrapper over a plain function"), so a direct call is checked the same way. A mistake fails on the view's first call, which the host's own test of that view catches. It validates every parameter name it is told to read (checked against `inspect.signature(func)`), and any identifier it derives — `f'{func.__module__}.{func.__qualname__}'` contains `<locals>` / `<lambda>` for a nested function, so validate it or require it explicitly. Every option after the first positional one is keyword-only (`*,`).

## 9. Jobs (scheduled background work)

- `jobs/thing_due_job.py` (file name matches the class, snake_cased):

```python
class ThingDueJob(Job):
    def initialized(self, data_handler: FooCoreLib):
        assert data_handler and isinstance(data_handler, FooCoreLib)
        self._foo_core_lib = data_handler

    def run(self):
        self._foo_core_lib.thing.notify_overdue_things()
```

- Yaml under the lib's own section (the `_target_` module path must match the real file):

```yaml
  foo_core_lib:
    jobs:
      thing_due:
        initial_delay: startup        # 'boot'/'startup' → runs immediately; else a pytimeparse duration
        frequency: 1d                 # omit for a one-shot job
        handler:
          _target_: foo_core_lib.jobs.thing_due_job.ThingDueJob
```

- Wire in `__init__` (after the services exist): `self.load_jobs(self.config.core_lib.foo_core_lib.jobs, {'thing_due': self})` — the dict maps job name → the `data_handler` passed to `initialized` (one lib passes the whole CoreLib; an older lib passes the one service it needs).
- `initial_delay` is MANDATORY (`load_jobs` raises `ValueError` when falsy). A job that is also a `CoreLibListener` is auto-attached.
- **A job that raises is only LOGGED** (§12). When a silent failure matters — a purge, a watchdog — the service method the job calls alarms through the lib's observer (the host's listener delivers it) and then re-raises; the job stays a one-line delegation.
- **A retention purge: one anchor timestamp per table, one period per table from config.** The cutoff (`SELECT now() - make_interval(months => :months)`) is computed by the DATABASE once per table per run and reused for every batch; a NULL anchor (an open case) is never purged; a period of 0 / empty means never. No per-row `expires_at` or retention class — changing a period then applies to every row, with nothing to backfill.
- **A batch run (a job, a one-shot backfill) logs its progress at INFO (operator):** each phase's start and end, each page (rows done, last id, elapsed, running counts) and each row (its id, the users it is about, its result). A run that logs only its start and its end looks stuck.
- **An import a host runs by hand follows the import the family already has (operator):** the same env var names, a
  log of what it will write and as whom followed by a wait before it writes, its own compose service and entrypoint
  with background jobs off, and its input folder out of Git and the image (it holds client data). It writes through
  the service the app writes with. One bad row never stops the others: a status-code error from any step of a row
  (a lookup's 404, a create's 400 or 409) is caught for that row. Each row saved logs a success line naming the
  record it went to and its identifying value, and the report ends with every row not imported: its row as the
  spreadsheet shows it (the header is row 1, blank rows counted), the identifying value as the file writes it, and
  why, so the operator can fix it or send it to the client.
- **A one-shot backfill is temporary code, marked for removal (operator):** every piece it adds (the service method, the paged read it needs, its wiring, the host's script and its own one-time docker compose file, their tests) sits between `# @DEPRECATED@ remove on <date>` and `# @DEPRECATED ENDS@`, or opens a whole file with the first, so one grep deletes all of it once it has run on production. It runs again safely: a row already done is skipped, never redone.
- **Test consequence:** a `startup` job queries its table the moment `start_core_lib()` runs — before any test created rows. The test helper must then pre-create tables on the FACTORY engine AND run `install()` before `start_core_lib()` (an older lib’s helper, §13.4). A lib with no startup jobs skips both.

## 10. SDK-backed backends (object storage etc.) — the `connections/` pattern

For a backend reached through an SDK that owns its own connection (boto3/S3, a database or
workflow-engine driver). A backend the lib reaches over plain HTTP is NOT this pattern — it is
a `client/` on `ClientBase` (§10a).

Three pieces, mirroring the DB stack (the current convention’s storage is the reference; the files are named after the BACKEND, with no lib prefix — `storage_connection_factory.py`, `storage_connection.py`, `storage_data_access.py`):

1. **`connections/storage_connection_factory.py`** — `class StorageConnectionFactory(ConnectionFactory)`. Validates EVERY required config key in `__init__` with a dedicated error type (`class StorageConnectionError(ValueError)`) BEFORE building anything — including pairwise rules (`access_key` and `secret_key` both-or-neither). **This validation layer is the ONE sanctioned `.get(...)` site:** it reads each key with `config.get('bucket')` etc. and raises its own explicit, named error — strictly louder and clearer than an attribute crash, which is the point of the no-defensive-reads rule. Builds the client once; `get()` returns a fresh thin `StorageConnection(self._client)`.
   **The heavy SDK import is LAZY** — `import boto3` is the first line INSIDE the `_build_client` staticmethod, never at module top. That keeps the SDK an optional dependency: the lib imports, config-validation tests run, and only actually connecting requires it installed. Consequently `boto3` is NOT in `requirements.txt`.
2. **`connections/storage_connection.py`** — lifecycle only: `__enter__` returns the raw client, `__exit__` does nothing. No verbs here.
3. **`data_layers/data_access/storage_data_access.py`** — `class StorageDataAccess(DataAccess)` owns ALL the verbs (`put`, `get`, `delete`, `exists`, `list` with pagination, `presigned_url`), each opening `with self._factory.get() as client:`. Returns small dataclasses (`StorageObject(key, size, etag)`), not raw SDK responses.

In the composition root the naming is literal: `storage_data_access = StorageDataAccess(StorageConnectionFactory(storage_cfg))` — the variable is named what it is (a bare `storage = ...` was rejected). Key-naming policy (prefixes like `originals/`/`markdown/`) is NOT a connection concern — it lives on the service that owns the keys, passed in as constructor args read from config.

Provider quirks are absorbed in the factory (`provider: minio` + `addressing_style: auto` → `path`). Ship `docker-compose-dev.yaml` with the real local backend (MinIO server + healthcheck + an `mc` one-shot that creates the bucket `--ignore-existing`) so `docker compose -f docker-compose-dev.yaml up -d` gives a working backend with documented stable credentials.

## 10a. HTTP APIs — the `client/` pattern on `ClientBase`

Full recipe: [`skills/core-lib-client/SKILL.md`](skills/core-lib-client/SKILL.md). Every HTTP API a
lib calls is a subclass of `core_lib.client.client_base.ClientBase` in `<lib>/client/`:

- **One class per file and per base URL**, named after the service (`AcmeCalendarClient` in
  `acme_calendar_client.py`); a provider's second host (its OAuth endpoints) is a second
  client composed in through the constructor.
- **Several providers behind one API** share an abstract `XClient(ClientBase, ABC)` declaring the
  method names; services depend on it, and the composition root keeps a `{ProviderEnum: client}`
  map that a row's provider column picks from.
- **Requests go through the base verbs** (`self._get/_post/_put/_patch/_delete(path, ...)`) — never raw
  `requests` or a second session; `set_timeout` in `__init__` always (the base has none).
- **Values come in as constructor params** read by the composition root, validated first with a
  plain `ValueError` (a missing argument — naming the key, never the value). Network errors become the lib's provider
  error raised `from None`; messages carry status and machine-readable error codes only.
- **Tests fake only `client.session`** — a `requests.Session` subclass recording each request and
  answering from a scripted queue; service suites swap the whole client through a utils seam for
  a fake subclass of the abstract client (§13.2, §13.4).

## 11. Migrations — exact conventions (this section was rewritten three times in review; every detail matters)

### 11.1 How Alembic is wired (no alembic.ini exists, anywhere)

`Alembic(core_lib_path, cfg)` — imported as `from core_lib.alembic.alembic import Alembic` — builds the alembic `Config()` IN MEMORY from the yaml node `core_lib.alembic` (base group provides: `script_location: data_layers/data/db/migrations`, `file_template: "%%(year)d-%%(month).2d-%%(day).2d_%%(rev)s_%%(slug)s"`, `version_file_name: '.migration_ver'`, `render_as_batch: false`, `version_table: alembic_version` — which your lib yaml overrides to `foo_alembic_version`). `script_location` is resolved relative to `core_lib_path` = `os.path.dirname(inspect.getfile(FooCoreLib))`, and the DB URL is built from `core_lib.data.sqlalchemy.config.url` — which is WHY the DB block must live at that exact path (§3.1). **Alembic creates its own engine from that URL** (it does not use the connection-factory registry). Migrations run through `EnvironmentContext` directly; `env.py` is stock boilerplate that is effectively bypassed — copy `env.py` and `script.py.mako` verbatim from a sibling lib and never edit them.

### 11.2 The files

- Filename: `<YYYY-MM-DD>_<N>_<reason_slug>.py` — produced by the `file_template`; the date is the creation date, `N` is the revision number, and the slug states the REASON (`create_db`, `add_creator_user_id`, `index_target_custom_field_history_fk`). Filename/sequence examples: an older lib’s `2024-04-02_1_create_db.py` … `2026-06-05_5_add_creator_user_id.py`. **For the BODY style, imitate the current convention’s `2026-06-21_1_create_db.py` — NOT an older lib’s 2024 file, which predates the entity-reference rule (it contains string-literal column/index names; old style, do not copy).**
- Module header, exactly:

```python
"""create_db

Revision ID: 1
Revises:
Create Date: 2026-06-21 08:26:06.852789

"""
from datetime import datetime

from alembic import op
import sqlalchemy as sa
from sqlalchemy import ForeignKey

from foo_core_lib.data_layers.data.db.entities.thing import Thing

revision = '1'
down_revision = None
branch_labels = None
depends_on = None
```

- `revision` is a bare integer as a STRING (`'1'`, `'2'`, …), `down_revision` is the previous number (or `None` for the first). Never uuid-style revision ids.
- `.migration_ver` (in the migrations dir) holds the latest revision number as plain text. `Alembic.create_migration(name)` maintains it (`rev_id = str(count + 1)`); if you hand-write a migration, update it yourself — **(divergence: an older lib’s is stale — says 9, has 11 files; don't repeat that)**.
- **While the lib is UNRELEASED there is exactly ONE migration.** Every schema change during initial development is folded into `<date>_1_create_db.py` — never a stack of `2_add_x.py`, `3_fix_x.py` before first release. After release, changes append sequential migrations following the same conventions (prefer `create_migration`-style generation, then hand-edit the body to the entity-referencing style below).
- **One change (one ticket) ships ONE migration per lib (operator).** Fold everything the change needs (tables, columns, data backfills) into one file numbered the default branch's head + 1, with the latest date in its filename and `Create Date`. When a merge brings in another migration with that number, renumber yours to the new head + 1 (filename, `revision`, `down_revision`, `.migration_ver`); never leave a stack of revisions from one change.

### 11.3 The body — everything referenced through the entities

```python
def upgrade():
    op.create_table(
        Thing.__tablename__,
        sa.Column(Thing.id.key, sa.Integer, primary_key=True, nullable=False),
        sa.Column(Thing.workspace_id.key, sa.Integer, ForeignKey('workspace.id'), nullable=False),
        sa.Column(Thing.name.key, sa.VARCHAR(length=255), nullable=False),
        sa.Column(Thing.kind.key, sa.Integer, nullable=False),
        sa.Column(Thing.position.key, sa.Integer, nullable=False, server_default='0'),

        sa.Column(Thing.created_at.key, sa.DateTime, default=datetime.utcnow),
        sa.Column(Thing.updated_at.key, sa.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow),
        sa.Column(Thing.deleted_at.key, sa.DateTime, default=None),

        sa.Index(Thing.INDEX_WORKSPACE_ID, Thing.workspace_id.key, unique=False),
        sa.Index(Thing.INDEX_WORKSPACE_NAME, Thing.workspace_id.key, Thing.name.key, unique=False),
    )


def downgrade():
    op.drop_table(Thing.__tablename__)
```

- Table names: `Entity.__tablename__`. Column names: `Entity.col.key` (works here — the mapping is fully configured by import time, unlike inside the entity's own class body, §4). Index/constraint names: `Entity.INDEX_*` constants. **The ONLY string literal permitted is the ForeignKey target** (`ForeignKey('workspace.id')`, with `ondelete='CASCADE'` where the entity declares it). Writing `'thing'` or `'workspace_id'` as a literal is exactly the "not paying attention to the smallest details" review rejection.
- **An enum value is its member's `.value`, never a bare number (operator)**: a default, a `WHERE` or a backfill names `LicensePlan.UNA_START.value`. Only a number that is no member stays a named constant, such as a data migration's shift (`PLAN_SHIFT = 1`): read off the enum, it would also apply a later renumbering.
- Type mapping: `IntEnum(X)` column → `sa.Integer`. `VARCHAR` keeps its exact length. `JSON` → `sa.JSON`, `Text` → `sa.Text`.
- Mixin columns are SPELLED OUT per table, in this order after the business columns: `created_at` (`default=datetime.utcnow`), `updated_at` (`default=datetime.utcnow, onupdate=datetime.utcnow`), `deleted_at` (`default=None`), and for token entities `deleted_at_token` (`sa.Integer, default=0`).
- Unique indexes over soft-deletable rows include the token column and take their name from the entity constant: `sa.Index(A.INDEX_DOCUMENT_USER, A.document_id.key, A.user_id.key, A.deleted_at_token.key, unique=True)`.
- `downgrade()` drops tables in REVERSE dependency order (children first).
- **A column nothing reads any more stays (operator).** The code stops using it; a migration drops a column only when the operator asks for the drop.
- Create parent tables before children within `upgrade()` (FK targets must exist).
- **A migration is written for Postgres, the only production database (operator).** Plain `op.alter_column` / `op.drop_column` / `op.add_column`, never `op.batch_alter_table` or any other step only SQLite needs; a migration SQLite cannot run is tested on Postgres (§13.5).
- **Before committing, verify the migration produces a schema IDENTICAL to `Base.metadata.create_all`** — run both against fresh databases and diff the reflected schema (tables, columns, types, nullability, defaults, indexes, uniques). Any drift means the migration (or the entity) is wrong.
- Nothing else goes in the migrations folder. No invented helper modules, no config, no README beyond what siblings have.

## 12. Framework contracts you must know (these bite; verified against core-lib source)

- **`CRUD.create(data)`** returns the ENTITY instance (id populated; session `expire_on_commit=False`, auto-commit on context exit). Validates with `strict_mode=False` (unknown keys pass; keys the entity lacks are skipped; `'id'` is skipped).
- **`CRUD.update(id, data)`** returns **`None`** (base). It validates with plain `validate_dict(data)` — which is ALWAYS strict-mode (see next bullet) — and does NOT filter soft-deleted rows. If your service needs a rowcount, your DA override must `return session.query(...).update(...)` itself.
- **`RuleValidator.validate_dict` gotcha:** the method's own defaults (`strict_mode=True, strict_output=False`) override the constructor's — constructor-level settings apply only when the caller passes `None` explicitly. `strict_mode=True` → unknown key raises `PermissionError`; `strict_mode=False, strict_output=True` → unknown key silently dropped. EVERY validation failure is `PermissionError` (wrong type, non-nullable None, failing `custom_validator`, unparseable datetime string).
- **`RuleValidator` holds one rule per key** (`self.rules[rule.key] = rule`): a second `ValueRuleValidator` for the same column silently replaces the first, so the later, looser rule wins. When both sides of a merge add the column, keep one rule, the stricter.
- **Nested `dict` / `list` validation goes through `custom_validator`** (no built-in nested option): call another `RuleValidator.validate_dict` inside it (`isinstance(v, list) and all(isinstance(i, dict) and inner.validate_dict(i) is not None for i in v)`).
  - **Hierarchies:** works at any practical depth. Build the validators bottom-up (innermost first), and each parent rule's `custom_validator` calls the level below. Every level enforces its own `mandatory_keys` / `nullable` / strict-mode rules.
  - **Failures:** any inner exception is re-raised as `PermissionError` for the outer key, with the inner one as `__cause__`. The top-level message is generic, so the real reason is at the end of the cause chain.
  - **Return value:** the callback must return exactly `True`.
  - **Falsy values:** keep the `isinstance` check, because the built-in type check skips falsy values such as `{}`.
  - **Output:** inner conversions are never written back to the result.
  - **Depth:** a deep enough nesting hits Python's recursion limit, and that `RecursionError` also surfaces as a misleading `PermissionError`. Keep it shallow. Pinned by `tests/test_db_rule_validator.py` `test_2`–`test_6`, full example in `docs/pages/core_lib_doc/rules_validator.md` ("Nested validation").
- **`get` on every CRUD base is wrapped in `@NotFoundErrorHandler()`, which raises `StatusCodeException(404)` on ANY falsy result** (None, `[]`, `0`, `''`). Services must try/except it when "absent → None" is the contract.
- **`@DuplicateErrorHandler()`** catches only `sqlalchemy.exc.IntegrityError` and raises `StatusCodeException(HTTPStatus.CONFLICT)`. It is NOT applied by the CRUD base — put it on your create paths.
- **`@ResultToDict()`** converts: Enum → `.value`; `datetime` → epoch FLOAT (`.timestamp()`); `date` → midnight epoch; `Decimal` → float; entity → dict of columns (+ loaded relationships, cycle-guarded); lists recursed; namedtuples → dicts; **`None` passes through**. So tests read `row[Thing.kind.key] == Thing.ThingKind.ALPHA.value` (an int) and timestamps as floats.
- **`@Cache`:** key is a `str.format` template bound BY PARAMETER NAME from the wrapped function's signature (positional, kwargs, then declared defaults) — a placeholder that names a non-parameter renders as `!M{name}M!`, a falsy param as `!E{name}E!`; newlines are stripped, the key is truncated to 250 chars, and spaces are REPLACED with underscores — so two calls differing only in a space, past char 250, or between two falsy arguments (`get(0)` / `get(None)`) SHARE one entry, and the second gets the first's result: build keys from ids, never free text (documented in `docs/pages/core_lib_doc/cache.md`). **Each handler takes what its backend can keep and raises for the rest, never rewriting it**: RAM any key, object and expire; Redis any key, a JSON value (`dict` / `list` / `int` / `str`) and whole milliseconds; memcached the same values, whole seconds, and python-memcached's own key limits (250 BYTES, no space or control character: `MemcachedKeyError`). RAM, Redis and memcached refuse an `expire` of zero or less (`whole_expire`; RAM with a 1 µs unit, so any positive time is kept); a store a handler cannot make (over its size limit, server down) raises and leaves the older value; a down Redis raises on every operation, a down memcached only on `set` (python-memcached answers reads as misses); core-lib never catches either (`tests/test_cache_handler_contract.py` pins the shared part). Redis and memcached keep JSON (int dict keys come back as strings, a hit is a copy); RAM keeps the object as given. Unknown `handler_name` raises `ValueError` at call time. `invalidate=True` runs the function FIRST, then deletes the key, and skips deletion when the function raises. String `expire` (e.g. `'1h'`) is parsed at decoration time, to exactly the time written. **A `None` result is NEVER cached** — `get`-swallowed-404 lookups (§6) hit the DB every call; there is no negative caching.
- **`IntEnum` TypeDecorator is truthiness-based.** READ side: a stored `0` comes back as `None` (`self._enumtype(value) if value else None`) — so **enum values MUST start at 1**. BIND side: a plain `enum.Enum` member (the convention, §4) is always truthy and binds its `.value` — but a python `enum.IntEnum` member with value 0 is falsy and binds NULL. Both directions are safe as long as values start at 1.
- **Mixins carry Python-side `default=` only** (no `server_default`, no `nullable=False`) and `_creation_order = 9998` pins them to the end of the table.
- **`DefaultRegistry.register` raises `ValueError` on a duplicate key** (hence guarded registration); `unregister` is silent when absent; `get()` with no key falls back to the FIRST registered object; `registered()` lists keys.
- **`start_core_lib()` raises `CoreLibInitException` if called twice** on the same instance.
- **`Observer.notify` re-raises listener exceptions** after logging them (§8) — a throwing host listener fails the service call that fired the event, post-commit.
- **`SqlAlchemyConnectionFactory`:** reads `create_db` (code default TRUE → `Base.metadata.create_all` at construction; base yaml ships `false` — prod relies on `install()`), `log_queries` → `echo`, `session.pool_recycle` (code default 3200) / `pool_pre_ping` always passed; `pool_size`/`max_overflow` are OMITTED for sqlite (unsupported-pool protocols). Session contexts auto-commit on clean exit and rollback on exception.
- **`build_url`:** `{protocol: sqlite, file: ':memory:'}` → `sqlite:///:memory:`. It strips a leading `/` from `file`, so an absolute SQLite path silently becomes relative — pass `os.path.relpath(path)`.
- **`@ResultToDict` epochs a NAIVE datetime as LOCAL time** (`.timestamp()`), so a naive-UTC column is off by the machine's UTC offset outside a UTC container. Tests derive expected epochs through `result_to_dict` itself (or run under `TZ=UTC`), never `calendar.timegm`.
- **`ConnectionFactoryRegistry.get_or_reg(node)`** keys on `_instance_key_` — the FIRST registration wins, so a second node under the same key silently gets the first engine — and registers a copy made with `OmegaConf.to_container(node, resolve=False)`: an interpolation pointing outside the node no longer resolves in that copy (§3.1). A node with `_target_` but no `_instance_key_` is instantiated unregistered, with only a warning.
- **`JobScheduler` catches `BaseException` around `job.run`, logs it and carries on** — a failing job raises nowhere and alarms no one (§9).
- **`@Transaction()` registers its `TransactionScope` in `CoreLib.transaction_scope_registry`, keyed by the calling thread**, only while the outermost decorated function runs. A nested `@Transaction()` on that thread joins it (no savepoints): only the outermost end commits. A worker thread (`asyncio.to_thread` included) finds nothing there, so it gets its own connection and commits on its own — a SQLAlchemy Session is not thread-safe.
- **Only a `TransactionalConnectionFactory` joins a transaction** (in core-lib, `SqlAlchemyConnectionFactory`). Its `get()` is `TransactionManager.get_connection(self)`: outside a transaction a new connection from its abstract `create_connection()`, inside one the transaction's one connection for that factory, created at its first use. Its connections are `TransactionalConnection`s: `in_transaction` and `open_blocks` are built in; the base `__enter__` counts the block and returns the abstract `open()`; the base `__exit__` ends the connection (abstract `end()`) outside a transaction, and inside one calls the abstract `flush()` after a clean block (the SQL is sent, ids are set, a duplicate raises `IntegrityError` at the DataAccess call) and the abstract `release()` when the last open block ends, after an error too (SQLAlchemy: `expunge_all`, so a block inside a block keeps the outer block's rows, and a block that raised saves nothing it had not sent); the transaction calls `end()` ONCE per connection, in join order: `(None, None, None)` commits and closes, an exception rolls back and closes. A custom backend with real transactions subclasses both and writes `create_connection`, `identity`, `open`, `flush`, `release` and `end`. The SQLAlchemy engine hides SQL parameters (`hide_parameters=True`): no error or log line shows the values written. The scope keys connections by the factory itself, never by its hash number, so equal factories (`==`) share one. The base `TransactionalConnectionFactory` builds `__eq__` and `__hash__` from one abstract `identity()`, a `str` naming what the connections reach (never a secret: anyone may print it), so the two can never disagree; a subclass never overrides them. `SqlAlchemyConnectionFactory.identity()` is its URL without the password (a password is a credential: the same user on the same database is one identity), and an in-memory sqlite (`sqlite://`, `:memory:`, `file::memory:`, `?mode=memory`) adds its engine: same-URL in-memory engines stay separate, a copied factory on one engine shares its session. Every other factory's `get()` behaves inside a transaction exactly as outside: Mongo needs a session passed to every call and a replica set, Solr / Elasticsearch / Object have no transactions, and a Neo4j `run` auto-commits.
- **Each block lets go of its rows, as outside a transaction**: the SQLAlchemy flush is followed by `expunge_all()`, so a later `get()` reads the database again (a raw update or another thread's commit is seen) and a returned row changed in memory is not saved. A lib on its own database login (§3.1) has another URL, so it is a second connection and can wait on this one's locks.
- **What a transaction does not do** (each pinned by a test): it does not serialize a check-then-write, so two requests both pass the check, and the database must refuse the second (a unique index, or a Postgres row lock); waiting inside it for another thread that writes the same database deadlocks; an `async def` or generator under `@Transaction()` runs its body after the transaction ended (the decorator logs a warning naming it when applied, but cannot see one hidden behind another decorator's plain wrapper); a DataAccess that commits or rolls back the session itself breaks all-or-nothing; one database reached by two URL spellings gets two sessions. A process forked inside a transaction starts with none (the registry clears itself in the child).
- **Ending several connections never stops half way** (`TransactionManager.end`): a failed commit rolls back the ones after it and is raised; a failed rollback is logged and the rest still end, and the caller gets its own error; an interrupt is caught like any error (`except BaseException`). A `SqlAlchemyConnection` whose rollback fails still closes its session, so the pooled connection goes back, and never commits (`tests/test_transaction_manager.py`).
- **A swallowed exception does not mark the transaction rollback-only.** A swallowed DB error still fails it: the flush failed, so the commit raises `PendingRollbackError` and nothing is saved. A swallowed non-DB error (a 404, a `ValueError`) lets it commit.
- **`@Cache` follows the transaction**: inside it a cached read neither reads nor fills the cache, and `invalidate=True` deletes only after the commit — dropped on rollback; a failing delete raises after the commit, and the others still run. The key is fixed at the call, each call deletes once (no dedup), on the handler registered at the call; a reader on another thread that loaded before the commit and stores after the invalidation leaves a stale entry, as without transactions (`tests/test_transaction_cache_edge_cases.py`). Outside a transaction `@Cache` is unchanged.
- **A transaction is atomic per database.** A write to another backend inside it is not undone by its rollback. Two SQLAlchemy databases are two sessions with no two-phase commit: when one commit fails the later ones roll back, but the earlier ones stay committed.

## 13. Tests — the philosophy and the exact mechanics

### 13.0 The bar: a suite that is HARD to pass

A suite that only walks the happy path is a green light with nothing behind it. Four standing requirements — the full treatment, with checklists, is [`skills/core-lib-tests`](skills/core-lib-tests/SKILL.md):

1. **Try to BREAK the code.** Hunt the input that makes it *silently wrong* — a plausible-but-incorrect number, not a raise; a raise is loud and someone notices. Ask of every method: what claim in the docstring has no assertion behind it, and which guard could I delete and still see green? (Actually try it.) Beware the **symmetric test** — encode/decode, write/read-back — which passes whatever the two halves agree on, including agreeing on the wrong thing; assert the intermediate form directly.
2. **Edge cases are mandatory, not extras.** Empty / exactly one / many; both ends of every boundary and one past each; **ties** (equal timestamps or scores — which wins, deterministically?); nulls on every nullable column; at the length limit and one over; another tenant's id; a soft-deleted row; the same call twice. And remember **empty is often a legitimate answer** — a guard that rejects falsy rejects it.
3. **Drive COMPLETE use cases end to end** through public services — the whole story a user performs, in order, asserting real values at each step. A flow catches what per-method tests structurally cannot: that step 4 still works after step 9 changed the definition, that ids from step 1 are valid at step 8, that two tenants running the same flow never see each other's rows.
4. **Use the REAL thing.** See §13.2 — a mock is a claim about a collaborator, and that claim is what breaks in production.

A test you were confident would pass before running it taught you nothing.

### 13.1 The formula (non-negotiable)

**A test asserts the data you WANT the function to return — recomputed independently — never the data the function happens to return.** Expected values are hardcoded literals or derived from the test's own inputs by DIFFERENT means than the code under test. Never echo a function's output back into its own assertion. Never loosen an assertion so a test passes. **When a test fails, the CODE is wrong — you fix the code, not the test.** A test that adapts itself to broken output is worse than no test. Prove strictness with a mutation check: temporarily break the production code (drop a decorator, flip a filter) and confirm the suite goes RED; revert. A scripted harness (many breaks, one suite run each) asserts each break's anchor text matches EXACTLY once before applying it — after a refactor a stale anchor silently skips its break — and restores in `finally`; after an interrupted run, confirm every anchor is back before trusting the next result.

### 13.2 Test the REAL composed stack — fakes hid real bugs

Suites run against the real `FooCoreLib` — real DataAccess, real `@Cache`/`@ResultToDict`/`@DuplicateErrorHandler`, real rule validators, real DB (in-memory sqlite), real backend (moto/MinIO for S3). Hand-written fake DAs/fake storage previously masked three shipped bugs in one lib: (1) a `server_default`-only column returning `None`/`DetachedInstanceError` on the real ORM, (2) a file extension computed from `enum.value` producing `.1`, (3) fake rows returning enum MEMBERS where the real stack returns int values. Permitted doubles, exhaustively:
- a backend that cannot run on a test host (the ~50-binary a newer lib pipeline), injected through a sanctioned seam (§13.4) or through a REAL production constructor parameter (a newer lib’s `DocumentService(extractors=[...])`);
- fake SDK MODULES for per-extractor/adapter units via `mock.patch.dict(sys.modules, {'fitz': fake})` (a newer lib’s `make_fitz_module.py` et al.) — import-level substitution of an uninstallable SDK, confined to those unit files;
- a mocked SDK client in the backend adapter's own unit file (§13.3);
- an HTTP API client's `session` (§10a): a recording `requests.Session` subclass in the client's own
  unit files and flow tests, and a fake subclass of the abstract client swapped in through the
  utils seam for service suites.
Nothing else — never monkeypatch the composed lib's internals from a test.

**A lib built on Postgres-only behaviour** — role grants, row-level security, arrays with a GIN index, `FOR UPDATE`, `make_interval` — **tests on a real Postgres container, never sqlite**: an emulation that passes proves neither the operator nor the permission. Ship it as `docker-compose-dev.yaml` with a fixed container name. Those suites are env-guarded (`skipUnless(os.environ.get('FOO_TEST_POSTGRES_URL'))`), so the repo also ships `run_tests.sh`, which fails when the output contains `skipped=` — a skipped suite is a green run that tested nothing.

### 13.3 Service-only — we test what we expose, and we expose services

- A test calls ONLY public service methods on the composed lib: `self.foo_core_lib.thing.create(...)`. **The DB DataAccess and the storage adapter are internal — never touched by a test: not to create fixtures, not as a read-oracle.** Grep the finished test file for `_da`, `._db`, `_storage`, or any `._<private>` on the lib object: ZERO hits.
- **No standalone DB-DataAccess test files.** The DA is exercised through its service. (Deleted in review: `test_data_access.py`, `test_document_*_data_access.py`, a DA-seeded cascade test, and a DA-direct search test whose behavior `lib.search` already covered.) The ONE sanctioned exception is the backend ADAPTER unit file (the current convention’s `tests/test_storage_data_access.py`): it constructs `StorageDataAccess` directly with a fake factory + mocked SDK client to pin the client-call contract — a "client test", kept OUT of the service suites. **(divergence: an older lib’s suite still builds a test-owned DataAccess for fixture wipes and history reads — legacy, do not copy.)**
- Fixtures are created THROUGH services (`workspace.create` → `collection.create` → `document.upload` → `document_collaborator.grant`); state is verified THROUGH services (`get`, `list`, `list_trash`, `search`, `is_favorite`, `get_markdown`, presigned URLs from `get_download_url`/`get_view_payload`).
- Whatever is only observable by reaching into internals gets re-expressed through the service or DROPPED — deleted categories, for the record: exact blob-key sets in storage; raw `deleted_at` reads ("trashed" is: absent from `get`/`list`, present in `list_trash`); cache-hit proofs that mutate the row behind the cache (cache correctness is observable only as write→read freshness); DA-monkeypatched race simulations (duplicate behavior is exercised by calling the service twice and asserting what it REALLY does); exact intra-type orderings that depend on `created_at` you cannot set through any service (assert set-membership, window sizes, and type-boundary ordering instead — never a flaky exact sequence).
- Storage-backed assertions through the service: markdown content via `get_markdown`; original presence via a presigned URL that contains the document's own `original_key` (taken from the upload's returned dict), a `Signature=` param, and `Expires=` ≈ `now + expiry` (absolute epoch, `assertAlmostEqual(..., delta=60)`).
- Allowed OUTSIDE the service suites, in their own plain-`unittest` files (no CoreLib): entity-introspection tests (`Entity.__table__.indexes` carries the FK index — an older lib’s `test_target_custom_field_history_entity.py` is the reference); pure-helper tests (slug/key derivation functions); the backend client adapter test above; an env-guarded REAL-backend integration test (`@unittest.skipUnless(os.environ.get('FOO_STORAGE_ENDPOINT_URL'), ...)`) that round-trips every verb and cleans up after itself.
- **A stateless pure ENGINE may be constructed directly — additively only.** `ScorerService()` with no arguments (no DataAccess, no DB, nothing faked) is not the bespoke harness this rule bans: nothing stands in for the composed lib, so no wiring bug can hide behind it, and asserting arithmetic against it is clearer than driving the same sum through publish-and-submit. The hard condition is that it never becomes the ONLY coverage: **every mode, branch and rule type tested directly on an engine must ALSO be reached through the public surface by at least one test** — a variant that appears only in engine tests leaves the wiring that selects it unproven while the suite stays green. Verify it per variant rather than assuming ("the engine is covered somewhere" is not the check): `for m in <every variant>; do grep -rl "$m" tests/*.py | xargs grep -l "<service>.<public_method>" || echo "$m is engine-only"; done`. Same for importing a private function into a test: allowed only for a defensive branch genuinely unreachable from the public API, and first ask whether that branch should exist at all (an unreachable arm is usually dead code — §13.0).

### 13.4 `tests/helpers/utils.py` — the one bootstrap

```python
import itertools
import os
import threading
import traceback

import hydra
from dotenv import load_dotenv
from hydra.core.global_hydra import GlobalHydra

from core_lib.core_lib import CoreLib
from foo_core_lib.foo_core_lib import FooCoreLib


class CoreLibInstance(object):
    instance = None
    config = None


threadLock = threading.Lock()

_project_ids = itertools.count(1)


def new_project_id() -> int:
    return next(_project_ids)


def load_config():
    if not CoreLibInstance.config:
        path = os.path.join(os.path.dirname(__file__), '..', 'data')
        load_dotenv(dotenv_path=os.path.join(path, '.env'))

        GlobalHydra.instance().clear()
        hydra.initialize(config_path=os.path.join('..', 'data', 'config'), caller_stack_depth=1)
        CoreLibInstance.config = hydra.compose('config.yaml')
    return CoreLibInstance.config


def sync_create_start_core_lib() -> FooCoreLib:
    threadLock.acquire()
    try:
        if not CoreLibInstance.instance:
            [CoreLib.cache_registry.unregister(key) for key in CoreLib.cache_registry.registered()]
            [CoreLib.observer_registry.unregister(key) for key in CoreLib.observer_registry.registered()]
            CoreLibInstance.instance = FooCoreLib(load_config())
            CoreLibInstance.instance.start_core_lib()

        # Clear the cache
        for key in CoreLib.cache_registry.registered():
            CoreLib.cache_registry.get(key).flush_all()
    except BaseException as e:
        print(''.join(traceback.format_exception(type(e), e, e.__traceback__)))
        raise e
    finally:
        threadLock.release()
    return CoreLibInstance.instance
```

- ONE composed CoreLib per test process, shared by every suite. **The `finally: threadLock.release()` is mandatory** — a lock still held after a failed boot deadlocks the next suite's `setUpClass` silently (the run just hangs). **(divergence: the sibling libs' helpers release only on the success path — a known footgun, already documented for the admin-backend harness; new libs use the `finally` shape above.)**
- `new_project_id()` is a MONOTONIC counter, not `random.randint` — the tenant key is uniquely constrained, so a random collision is a hard 409 mid-suite. (Libs whose tenant key is not unique, like task, may use `random.randint(1000, 10000)` per test file; when in doubt, the counter.)
- **Startup-job variant** (needed ONLY when the lib schedules a `startup` job that queries a table immediately — an older lib’s real helper, at its divergent path `tests/utils/helpers.py`): before constructing the lib, pre-create the tables on the FACTORY engine and run install —
  `db_factory = CoreLib.connection_factory_registry.get_or_reg(config.core_lib.data.sqlalchemy)` → `Thing.__table__.create(db_factory.engine, checkfirst=True)` → construct → `instance.install(config)` → `start_core_lib()`. (Remember §7: Alembic runs on its OWN engine — for `:memory:` sqlite the factory-engine `create` is what the lib's queries actually see.)
- Test-only stand-in entities (rows your queries JOIN against but another lib owns, e.g. a `User`) live in `tests/data/entities/` and are created the same way (`TestUser.__table__.create(engine, checkfirst=True)`) inside the helper.
- **Backend-control seams live HERE, not in tests:** a `@contextmanager def use_markdown_extractor(lib, extractor):` that swaps `lib.document._markdown_extractor` and restores it in `finally`. A test uses the context manager; only utils knows the private attribute. (For a stateless lib, prefer the front door: a newer lib’s orchestration units pass controlled extractors through the REAL production constructor parameter — `DocumentService(selection_service=..., extractors=[...])` — nothing monkeypatched.)

### 13.5 `tests/data/` — config + env

- `config/config.yaml`: `defaults: [core_lib, foo_core_lib, foo_core_lib_test]` where `foo_core_lib_test.yaml` (same dir, starts `# @package _global_`) carries test-safe overrides. For a DB lib that is where sqlite goes, since the packaged DB block is fixed (§3.1): `create_db: true` (tests rely on `create_all`, not Alembic — except one variant) and the WHOLE `url` — `protocol: sqlite`, `file: ':memory:'`, and `username`, `password`, `host`, `port` all `~`. `build_url` reads every key, so one left out resolves its `${oc.env:POSTGRES_*}` and the boot dies on a variable no test sets. An older lib’s also sets `version_table` + job config; an older lib’s sets a fake `api_key: SOME-KEY` so any eager construction succeeds. A lib with no DB whose packaged yaml is fully env-driven may not need the third group — then use `defaults: [core_lib, foo_core_lib, _self_]` plus inline keys for anything extra (e.g. a composed sibling's section). Never compose a sibling REPO's config group (§3.4).
- `.env` (loaded by `load_config`): no DB values — the test yaml above carries the DB; `MEMCACHED_HOST=localhost` (cheap insurance — §3.4); backend endpoints → **`http://127.0.0.1:9000`, NEVER `http://localhost:9000`**: on Windows `localhost` resolves to IPv6 `::1` first and a moto/MinIO bound on IPv4 stalls EVERY NEW connection ~60s before falling back — an 8-second suite becomes ~17 minutes at ~0s CPU, and the only tell is `create_connection` at the top of a `faulthandler` dump.
- Local S3 without Docker: `pip install "moto[server]"`, run exactly ONE `python -m moto.server -p 9000` (several instances on one port scatter requests and stall), create the bucket once via boto3. boto3/moto are dev-env deps, never `requirements.txt`.

### 13.6 Writing the suites

- **One `unittest.TestCase` class per file, every test a method of it.** File `test_thing_service.py` → `class TestThingService`. Merging multiple classes into one was a review requirement, not a preference.
- `setUpClass` is exactly: `cls.foo_core_lib = sync_create_start_core_lib()` — the attribute is the FULL lib name (`cls.foo_core_lib`, `cls.foo_core_lib`), never `cls.lib`.
- Access is inline and fully spelled at every call site: `self.foo_core_lib.thing.create(...)`. **No `@property` accessors, no `service = self.foo_core_lib.thing` aliases, no helper indirection that hides which service a failing line hit.** Small `_seed()`/`_upload()` fixture helpers ON the test class are fine — they still call services with the full spelling.
- The DB (and bucket) are shared across the whole run: every test takes a fresh `new_project_id()`, never assumes an empty table, an absolute autoincrement id, or `id == 1`. "ids are monotonic" is asserted relatively (`second > first`).
- Unknown-id branches probe with a constant far above any autoincrement: `ABSENT_THING_ID = 2_000_000_000` — never `99`/`999` (a long-lived shared DB WILL reach those).
- Dict fields are read with entity keys — `row[Thing.name.key]`, `row[Thing.kind.key]` — never string literals.
- **Never hardcode a test module's dotted name** (`'tests.test_thing.view_client'`): it is `test_thing` or `tests.test_thing` depending on whether discovery ran with `-t`, so the test passes one way and fails the other. Build it from `__name__`.
- Enum columns assert the INT value (and optionally round-trip: `Thing.ThingKind(row[Thing.kind.key]) is Thing.ThingKind.ALPHA`).
- Log-contract tests use `assertLogs` on the service's module logger (warning fallbacks, swallowed extraction errors) — asserting the documented side channel, not internals.
- Patching a MODULE-LEVEL tuning constant (`document_service.EMPTY_TRASH_BATCH = 2`) to force loop boundaries is allowed — always restored in `try/finally`. Patching methods/attributes of the composed lib is NOT (the one exception is the utils-owned seam, §13.4).
- Exercise error paths as the service defines them: 409 via a real duplicate through the real DB (`assertRaises(StatusCodeException)` + `status_code == HTTPStatus.CONFLICT`), 404/`None` via the service's own contract, `ValueError` for missing args, `PermissionError` for rule-validator rejections — with a follow-up assertion that the failed call left the data untouched (read it back through the service).
- The composed-lib smoke file (`test_foo_core_lib.py`) asserts the PUBLIC surface only: every service attribute exists and works end to end with one real call each; config threading is proven through BEHAVIOR (an env-value visible in an output), not by reading private fields.
- Suite hygiene facts: the hydra `version_base` UserWarning at bootstrap is expected noise; run with `PYTHONPATH="../core-lib;." python -P -m unittest discover -s tests -p "test_*.py"` (`;` on native-Windows Python, `:` on POSIX — sibling repos on the path as needed, e.g. library adds `../a newer lib-core-lib`). **`-P` is required**: without it the working directory's (or core-lib's) `tests` package shadows the lib's own and every module fails to import.
- **No secret is committed, not even a test one.** A secret the lib needs (an encryption key) is `${oc.env:FOO_…}` with no default in the packaged yaml; `load_config` generates a fresh one into `os.environ` before `compose()`, and the test yaml carries no key.
- **Prove the suites hit a real database**: one file reaches the shared engine (`CoreLib.connection_factory_registry.get_or_reg(config.core_lib.data.sqlalchemy).engine` — the one sanctioned look past the services) and asserts dialect `sqlite`, every table present, a service write visible as a row, and a NOT NULL violation raising `IntegrityError`.
- **Migration test**: `install()` against a SQLite FILE in a temp dir (Alembic opens its own engine, so `:memory:` migrates a throwaway database; `relpath`, §12) and compare the inspected tables, columns, indexes and constraints with `Base.metadata.create_all` on a second file. Once a migration alters a column, which SQLite cannot without batch mode (never written, §11), the test runs on the Postgres of §13.2 instead, env-guarded and through `run_tests.sh`: drop the lib's tables and its alembic version table, `install()`, inspect, `uninstall()`, `create_all`, compare, drop again (calendar-core-lib's `test_migration_matches_entities.py`).

## 14. Packaging / repo hygiene

- `requirements.txt` — RUNTIME deps only: `core-lib` first, then real runtime deps (`temporalio`, another `*-core-lib` your lib composes). Test-only deps (hydra, python-dotenv, freezegun, boto3, moto) come from the dev environment — never listed. Optional backends stay optional via the lazy-import pattern (§10). **(divergence: an older lib’s file omits `core-lib` — an inconsistency, not a convention.)**
- **`setup.py` reads text, never imports.** `__version__` comes from `foo_core_lib/__init__.py` by regex and requirements from `requirements.txt` line by line — never `import foo_core_lib` (its deps are absent in an isolated build) or `pip._internal` (not an API). `packages = find_packages(exclude=['tests', 'tests.*']) + find_namespace_packages(include=['hydra_plugins.*'])`: without the exclude the wheel installs a top-level `tests` package that collides with every other lib's. The generator template still does all three wrong.
- **`MANIFEST.in` ships the migration templates**: beside `recursive-include foo_core_lib *.yaml`, add `recursive-include foo_core_lib/data_layers/data/db/migrations *.mako .migration_ver` — without them an installed lib cannot run `install()`. Prove packaging by building the wheel, installing it into a clean venv, and composing + `install()`ing from outside the repo (delete a stale `build/` first; it leaks old files into the wheel).
- If the lib uses coverage: `.coveragerc` with `source = foo_core_lib`, `branch = True`, omit `foo_core_lib/data_layers/data/db/migrations/*`. Never commit the data files (rule at the top of this document) — `.coveragerc` IS tracked, only its output is ignored.
- **`.gitignore` covers every generated artifact, not just the ones this lib happens to produce today.** Bytecode and caches are written by whichever tool someone runs once, and then get swept in by a wide `git add`. The canonical list — keep the repo's own file and `core_lib_generator/template_core_lib/.gitignore` **in step**, since the template is what every generated lib inherits:

  ```gitignore
  # PYTHON
  /venv
  .venv
  **/*.py[cod]          # .pyc AND .pyo AND .pyd in one pattern
  **/__pycache__/
  __pycache__/
  *$py.class

  # CACHES — every tool that writes one, whether or not this lib uses it today
  .pytest_cache/
  .mypy_cache/
  .ruff_cache/
  .hypothesis/
  .tox/

  # COVERAGE — local run artifacts; `.coveragerc` itself stays tracked
  .coverage
  .coverage.*
  coverage.xml
  htmlcov/

  # BUILD
  *.egg-info
  *.eggs
  build/
  dist/
  ```

  Two things the older files got wrong and a new one must not repeat: `/venv` alone misses `.venv` (the leading slash anchors it to the repo root and the dot-form is a different name), and `**/__pycache__/*` ignores a cache directory's CONTENTS but not the directory — pair it with, or replace it by, a trailing-slash `__pycache__/`. Prefer `*.py[cod]` to listing `*.pyc` and `*.pyo` separately; it also covers `.pyd`.
- No `npm run build`-style heavy steps in any Dockerfile — install dependencies only.
- Constants that multiple modules need live in `constants.py` (or a dedicated constants module) — never in a heavyweight module whose import drags in half the lib; that is how circular imports are born.

## 15. Build order (follow it top to bottom)

1. Skeleton: package dirs + every `__init__.py` (§2), `constants.py`, `requirements.txt`, `.gitignore` (+ `.coveragerc` if using coverage).
2. Config: `config/foo_core_lib.yaml` (+ empty `config/__init__.py`), searchpath plugin, repo-root `core_lib_config.yaml` (if the lib has install/CLI). Every future config key goes here FIRST.
3. Entities (+ nested enums, INDEX_ constants, mixins).
4. DataAccess per entity (CRUD base + rule_validator + domain queries).
5. Services per entity (`Service` base, decorators, tenant boundary, events fired via `@Observe` if any).
6. Composition root (guarded registrations, `get_or_reg`, services in dependency order, install/uninstall) — plus observer/jobs wiring if used.
7. The ONE first migration + `env.py`/`script.py.mako` copied from a sibling + `.migration_ver` = `1`. Verify schema identity against `create_all`.
8. Test bootstrap: `tests/helpers/utils.py` (§13.4, with the `finally` release), `tests/data/config/config.yaml` (+ `foo_core_lib_test.yaml` or inline `_self_` keys), `tests/data/.env`.
9. Service test suites, one class per file, written to §13. Entity/helper/adapter plain-unittest files as needed.
10. Run the FULL suite from the repo root; then mutation-check at least the cache decorators and one rule validator; then run a sibling lib's suite to confirm you broke nothing shared.

## 16. Things to AVOID (each rejected in review or debugged at cost)

1. Inventing any pattern the sibling libs don't use (§0) — including "improvements".
2. Hand-rolled CRUD in a DataAccess (`session.add`/`session.flush` loops) instead of the CRUD bases.
2a. A `create` override on a DataAccess, a second `create_rule_validator`, or an allow-list entry restating a column's type or `nullable=False` (§5.1).
2b. A `@dataclass` declared under `data_layers/service/` — data types belong in `data_layers/data/data_types/` (§4.1). (First check it shouldn't just be the entity — §4; and anything error-shaped goes to `error_handling/` instead — §4.2.)
2c. An `errors.py` / `exceptions.py` holding several classes, or an error type filed outside `error_handling/` because "it is a dataclass, not an exception" (§4.2).
2d. A file under `data_layers/service/` whose name ends in neither `_service.py` nor `_helper.py` (§6.1).
2e. A column name written as a string literal anywhere outside an entity declaration or a migration — including inside a set, tuple or module constant, where a stale name fails SILENTLY (§4.3).
2f. A helper whose only callers are its own tests. Coverage proves it RUNS, not that anything needs it — check for a caller in library source (excluding docstring text that merely contains the name), and if the property it guarded is real, re-test it through the path the library actually takes (`skills/core-lib-tests`).
3. Calling or testing a DB DataAccess from outside the lib. Standalone DB-DA test files (the backend client-adapter unit is the one exception — §13.3).
4. A bespoke test harness that wires DAs+services directly instead of `sync_create_start_core_lib()`.
5. Fake DAs / fake storage inside service tests (they hid three real bugs — §13.2).
6. `@property`/alias indirection in tests; `cls.lib`; anything but the full inline spelling.
7. Plural public service attributes (`self.documents`); exposing a DA publicly.
8. `.get('key', default)` / `try` around config reads in composition/services (the connection-factory validation layer is the one sanctioned `.get` site — §10); missing keys in the packaged yaml.
9. Bare `${oc.env:...}` for booleans/numbers in a NEW lib's yaml (string-truthiness bug) — always `oc.decode`. The DB block's `port` is the one exception (§3.1).
10. Composing a sibling repo's hydra config group in any defaults list.
11. Missing `config/__init__.py` (or any package `__init__.py`).
12. `localhost` in backend endpoints (Windows `::1` stall) — `127.0.0.1`.
13. More than one moto/MinIO bound to a port; per-run bucket wipes that tests don't need.
14. `random.randint` for a uniquely-constrained tenant key in tests; magic absent-ids like `99`.
15. String literals for table/column/index names in MIGRATIONS (entity refs only — §11.3; note the entity class body itself is the opposite, §4); uuid revision ids; multiple migrations before first release; a stale `.migration_ver`.
16. `server_default` without `default=` on an entity column; `__mapper_args__` on an entity (§4).
17. Enum values starting at 0 on an `IntEnum`-typed column.
18. Unguarded `cache_registry`/`observer_registry` registration; shadowing `CoreLib.attach_listener` instead of `attach_foo_listener`.
19. Editing a test to make it pass; echo-assertions; exact-order assertions over `created_at` ties; tests that "pass with broken data".
20. Heavy SDK imports at module top for optional backends (`import boto3` belongs inside the client builder); optional backends in `requirements.txt`.
21. Deriving strings from `enum.value` when the NAME is meant (`.1` extension bug).
22. Releasing the test-bootstrap lock only on the success path (deadlocks the whole run on a failed boot — §13.4).
23. Committing `.coverage` files; letting a Dockerfile run build steps beyond dependency installation.
24. Speculative surface in a first version (§0); an error class nobody catches by type (§4.2); a tuning knob in config (§6); a by-id method without the tenant key (§6).
25. Keeping the template's `_instance.py`, `.dockerignore` or `setup.py`/`MANIFEST.in` as generated (§2, §14); a committed test secret (§13.6).
26. A lib-prefixed database key (`FOO_DB_PROTOCOL`, `FOO_DB_FILE`, …), or any other change to the DB block (§3.1).
27. Any `import` or `__all__` in `foo_core_lib/__init__.py`, such as re-exporting `FooCoreLib` "for convenience". `setup.py` imports the package to read `__version__`, so the re-export loads the whole lib before its dependencies are installed and the build fails (§1).
28. `session.commit()` / `session.flush()` in a DataAccess — the connection commits on exit (§5).
29. An enum declared at module level beside its entity (§4).
30. A constant declared between functions, or beside the one function that reads it, instead of at the top of its file ("Constants live at the top of the file").
31. A Service that touches a session at all (operator): opens one (`with … as session`), takes or passes one; a `session` parameter on a DataAccess; a `transaction()` / `*_in_transaction` / `get_for_update(session, …)` method. Use `@Transaction()` on the Service method, and only DataAccess calls inside it (§6).
32. A class that stores, finds or reaches into instances of itself: a class-level dict of its own instances, a static "current one" lookup, a method reading another instance's `_private` fields. Split it into a dataclass (data), a `Registry` (store) and a logic class ("One class, one meaning").
33. The same logic in two places, a test included: a method pasted from its neighbour with another value or call ("Only what is needed", "No repeated logic").

## 17. Final checklist before handing the lib over

- [ ] Package imports clean with NO optional SDKs installed (`python -c "import foo_core_lib"`).
- [ ] `foo_core_lib/__init__.py` holds only `__version__`: `grep -nE "import|__all__" foo_core_lib/__init__.py` prints nothing.
- [ ] `FooCoreLib(compose)` constructs twice in one process without registry explosions (guards work).
- [ ] No repeated logic: every function the change adds was compared with its neighbours (`skills/core-lib-reuse`, "No repeated logic").
- [ ] All public attributes are singular service names; every service subclasses `Service`; no DA reachable publicly.
- [ ] `config/__init__.py` + `hydra_plugins/.../__init__.py` exist; `pkg://foo_core_lib.config` composes from a scratch dir.
- [ ] Every config key code reads exists in `foo_core_lib.yaml`; env-sourced booleans/ints wrapped in `oc.decode`; DB block at `core_lib.data.sqlalchemy`, copied unchanged from §3.1; `version_table: foo_alembic_version` present.
- [ ] ONE migration; filename/date/rev/slug per §11.2; body references entities only (the current convention’s style, not an older lib’s 2024 file); `downgrade()` reverse order; `.migration_ver` = `1`; schema byte-identical to `create_all`; `install()`/`uninstall()` run against a scratch DB.
- [ ] `tests/helpers/utils.py` matches §13.4 including the `finally` lock release (only if startup jobs); the test yaml puts the DB on sqlite `:memory:` (§13.5); `.env` has `127.0.0.1` endpoints, `MEMCACHED_HOST`.
- [ ] Every service suite: one class per file; `cls.foo_core_lib`; inline access; fresh `new_project_id()` per test; `ABSENT_* = 2_000_000_000`; `Entity.col.key` for every dict read; zero `_da`/`_db`/`_storage` greps.
- [ ] Mutation check done (break code → red; revert → green). Full suite green from a clean checkout with only the documented env (moto/MinIO where applicable).
- [ ] `requirements.txt` runtime-only; nothing under `.coverage*` tracked.
- [ ] `grep -rn "\.commit()\|\.flush()" data_layers/data_access/` and `grep -n "^class .*Enum)\|__mapper_args__" data_layers/data/db/entities/*.py` print nothing, and a test walks `entities/` for both entity rules (§4, §5).
- [ ] The run reports no `skipped=`, under both `discover -s tests` and `-t .`; a lib on Postgres-only features ran on real Postgres (§13.2).
- [ ] Wheel built and installed into a clean venv: no `tests` package inside, `script.py.mako` + `.migration_ver` present, composes and `install()`s from outside the repo.

---

# Appendix — rules from the sibling libs not covered by the recipe

Distilled from the sibling core-libs' own `AGENTS.md` files. They complement
§0–§17; wherever they appear to overlap, **the recipe above wins**.

## A1. No single-letter loop variables (except `i` / `j`)

Loop variables and comprehension bindings get **meaningful names** in both
production code and tests. `for row in rows`, `for document in documents`,
`for cell in row`, `for candidate in candidates` — never `for r in rows`,
`for d in docs`, `for k in storage.blobs`. The only allowed single letters
are `i` / `j` as canonical integer counters in `range(...)` loops; everything
else (`a`, `b`, `c`, `d`, `e`, `k`, `n`, `o`, `p`, `r`, `s`, `t`, `v`, `x`,
…) is banned. Tuple unpacking follows the same rule:
`left, right = sets[i], sets[j]`, not `a, b = sets[i], sets[j]`.

## A2. Specs are frozen dataclasses, not dict literals

When a "spec" — a plain-data description of rules / stages / scores /
config that a consumer module reads — is authored, model it as a **frozen
dataclass DSL owned by the consumer module**, never as a nested-dict literal.

```python
@dataclass(frozen=True)
class Rule:
    field: str
    operator: Operator
    value: Any
    meta_data: Optional[dict] = None

MY_SEED = Seed(
    key='acme', name='...', stages=[
        StageSeed(name='...', eligibility=[in_(RecordTypeField.key, ['user'])],
                  scores=[score_equal(TierField.key, 'premium', 20)]),
    ],
)
```

Renames are then caught by the type checker instead of a string grep, authors
can't typo a field, and reviewers read operator semantics from the helper name
(`score_between`, `gte`) instead of decoding a raw dict. The consumer walks the
dataclass directly; a `to_dict()` (if any) is for logging only, never the
input path. Add helper constructors (`equal`, `gte`, `in_`, …) on demand.

## A3. Keep each layer dependency-pure — enforce direction with a boundary test

Dependencies flow one way: a lower/transport layer stays free of the
higher layer's frameworks. A concern that belongs to the higher layer (a
validation framework like Pydantic, an agent-only contract) lives **in** that
higher layer, so the lower one keeps a minimal dependency set and can be
consumed on its own.

Lock the direction with a **boundary test** that fails if the lower-layer
package imports the higher-layer package. The test — not a comment — is what
keeps the layering from eroding as the code grows.


## A4. State transitions — history + outbox + observer event

Where a service models a stateful entity, every state transition should, in
addition to firing the observer event, write:

- a **history row** (a full snapshot of the changed fields), and
- an **outbox row** (an event log, with optional async-worker metadata),

so downstream consumers and audit trails stay consistent. Pass **raw values**
(enum members, native `datetime` objects) to the history service's `create`
— not values already converted by `@ResultToDict` — because the DA's
`setattr` loop converts `Enum` → `.value` itself.

## A5. Redacting sensitive data — one path, zero disclosure

If the library ever emits a preview / log / error for a value that may be
sensitive (PII, secrets, credentials), redact it to **zero bytes** of the raw
value — e.g. `[REDACTED, len=N]`, pattern name + length only, never a prefix,
suffix, hash, or partial. Route every redaction through **one** function so a
new call site can't reintroduce a leak. A debug flow that genuinely needs more
is a **separate** function with the trade-off stated in its docstring — never a
loosening of the shared one.

## A6. Declare a variable before the branches that assign it

When `if` / `elif` branches assign a name that is read after them, declare it
first, on its own line, with the value it keeps when no branch applies:

```python
cookies = {}
if WebHelpersUtils.get_server_type() == WebHelpersUtils.ServerType.DJANGO:
    cookies = request.COOKIES
elif WebHelpersUtils.get_server_type() in (WebHelpersUtils.ServerType.FLASK, WebHelpersUtils.ServerType.FASTAPI):
    cookies = request.cookies
token = cookies.get(self.cookie_name)
```

Python does not need the declaration; the reader does. It shows, before the
branches, that the name exists and what kind of value it holds, so the line
that reads it afterwards holds no surprise. Do not delete it to save a line.

End such a chain with `elif`, not with an `else` that assigns the name too.
A declaration that every path overwrites is never used, and SonarCloud reports
it as an unused assignment.

---

