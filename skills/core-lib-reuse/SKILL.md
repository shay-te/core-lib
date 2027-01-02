---
name: core-lib-reuse
description: MANDATORY — load this skill BEFORE writing ANY helper, utility, decorator, converter, guard, encoder, parser, date/string/enum function, or a `helpers.py`/`utils.py` module in a *-core-lib; and before hand-writing a try/except or a dict-building loop that a core-lib decorator already does. Inventory of what `core_lib` already provides, so you call it instead of re-implementing a thinner, subtly-wrong copy.
---

# Check core-lib before you write a helper

A core-lib sits on top of `core_lib`, which already ships the conversions,
decorators and guards most libraries reinvent. **A re-implementation is almost
always THINNER than the original**, which is why this hides so well: the copy
looks correct, passes its tests, and silently drops the cases the original
handles.

The real example this skill exists for:

```python
# ⛔ WRONG — a hand-rolled result_to_dict that converts NOTHING
def _row(entity_row) -> dict:
    return {c.key: getattr(entity_row, c.key) for c in type(entity_row).__table__.columns}

# ✅ RIGHT — the same walk, plus enum -> int, datetime -> epoch, Decimal -> float
from core_lib.data_transform.result_to_dict import result_to_dict
result_to_dict(entity_row)
```

Both produce a dict of the same keys. Only one produces a payload that
survives JSON serialization — and the difference surfaces at a host, not here.

## The rule

**Grep before you write. If `core_lib` does 80% of it, call it and add the 20%.**
If the code you need to read lives in a repository the workspace lacks, stop and
ask the operator for it; never guess it (operator).

```python
encoded = result_to_dict(value)          # core-lib's job
return {k: v for k, v in encoded.items() if k not in _NOT_IN_A_TEMPLATE}
```

And when you DO have to write one, say in the docstring that you checked and
what core-lib lacks — so the next reader does not re-run your search.

**A helper two packages need lives in the lowest one both import.** Grep the
libs this one imports AND the projects that import it: logic found on both
sides moves into the imported lib (domain-free logic into `core_lib`), and
both sides import it. Never a copy on each side.

**Search for a constant before you declare it, in every repo of the task
(operator, strict).** Grep what it holds, not only the name you picked: a copy
hides under another name.

```bash
grep -rnE "KIND\.value: Target\.MEMBER" <task folder> --include=*.py    # a dict's content
grep -rnE "Status\.(PAID|REFUNDED)" <task folder> --include=*.py       # a list's members
grep -rn "'start_row'" <task folder> --include=*.py --include=*.js      # a key's value
```

Same content and meaning: import it. Part of yours: build on it (`BASE + (...)`).
Only a list that is chosen for another reason is its own constant, and its comment
says what decides its members.

**A member of a family supports what its siblings support (operator).** A new or
lagging one, and one that wraps another, takes the same option under the same name
and default and passes it through. Read how the siblings do it first, and reuse
that: never a second way, and nothing no sibling has without asking the operator
first (AGENTS "Only what is needed").

**No auto-save in a host's UI unless the operator asks for it (operator).** A
settings form or edit drawer calls the save API only on its Save / Create
button, creating and editing alike (AGENTS "Only what is needed").

**Visitor text in a host's UI says what happens next (operator).** Never how the
system treats the visitor: no profile condition on a confirmation, no note under
an input about what it does not do (AGENTS "Only what is needed").

**One route serves one record or many (operator).** A call that can act on
several records takes their ids as a list, and one record is a list of one:
never a second, bulk route or method beside the single one.

**A literal written in two places is one constant (operator).** A route rule
several routes share is one constant that each route reads; a rule only one
route uses stays a literal on that route (AGENTS "Constants live at the top of
the file").

**A name shown in two places reads one source (operator).** A message naming a
form field calls the function the form takes its label from, never a second
lookup (a stored definition's name or display label): the words differ by
language, and a stored label can outlive the setting that chose it (AGENTS
"Only what is needed").

**Before any change, trace the data to its source; fix it there (operator,
strict).** Find where the data is produced and saved (the caller's input, an AI
instruction, the write) and name it in the plan. The server sends data ready to
show: a frontend function that parses, splits or repairs it is wrong, so change
what the server sends.

## No repeated logic, in any file (operator, strict)

The same logic never stands twice: not in a service, a DataAccess, an API client,
a route, a screen, a store, a hook, a stylesheet or a test. A copy hides most
easily right next to its original.

| Looks like | Becomes |
|---|---|
| `on_reschedule_x` pasted from `on_cancel_x`, other data saved | one private helper that takes the data |
| `_update_event` beside `_delete_event`, another call inside | one helper that takes the call (`change_event: Callable`) |
| two calls checking the same arguments and building the same URL | one helper that checks and answers the path |
| `_assert_own_x` beside `_assert_own_y` | one `_assert_own` that takes the getter |
| a third `try` / `except` mapping the same error | one context manager that takes the message |
| two screens handling the same refused save | one helper that takes what each does next |
| two new methods opening with the same reads (`list_x_choices`, `change_x`) | one private helper answering what both read |
| the same lookup dict built in two methods (`{TYPE: ADMIN_TO_USER, ORGANIZATION_ID: id}`) | one private helper both call (`_get_user_conversation_ids(organization_id)`) |
| a test's second copy of a thread or setup block | the suite's helper, widened to take the actions |

- **The older code moves onto the shared function in the same change.** Never leave
  the original as it was with a shared version beside it.
- **A lock, a check or a return value copied along with a pattern goes** unless this
  flow uses it: first see what already guards the write.
- **Compare the new functions with each other too, their opening lines included**: two methods of one feature,
  written together, share a setup block no older code shows.
- **A check a public route needs is not copied to the signed-in one**: there only our own client calls, so read
  the key directly and let a missing one fail (AGENTS.md, "Wrong input fails").
- **Two questions may keep two methods, never two calculations.** Two reads asked by
  different ids both call one private calculation. One method taking both ids would leave
  a required argument unused.

**The check, before saying a task is done.** List what the whole change adds,
committed or not, new files included, and compare each function with its neighbours
in the file and with the one it was modelled on, and check every parameter it adds has a caller that sends it. The services alone are not enough:
the API client, the screens and the tests hide copies too.

```bash
git diff $(git merge-base origin/master HEAD) | grep -E "^\+.*(def |class |const .* = )"
git ls-files --others --exclude-standard     # new files the diff does not show: read them too
```

## Inventory — what `core_lib` already provides

**Decorators (reach for these before any try/except or manual conversion)**

| Need | Use | Notes |
|---|---|---|
| service returns dicts, not ORM rows | `@ResultToDict()` — `core_lib.data_transform.result_to_dict` | walks entities/lists/tuples/Rows; converts enum→`.value`, datetime/date→epoch float, `Decimal`→float, follows relationships |
| the same conversion mid-function | `result_to_dict(value)` (the plain function) | same module |
| raise 404 when a getter finds nothing | `@NotFoundErrorHandler()` — `core_lib.error_handling.not_found_decorator` | raises `StatusCodeException(404)` when the result is **falsy**; already on the CRUD bases' `get` |
| map a uniqueness violation to 409 | `@DuplicateErrorHandler()` — `core_lib.error_handling.duplicate_error_decorator` | never hand-write `except IntegrityError` |
| cache a read | `@Cache(KEY, handler_name=...)` — `core_lib.cache.cache_decorator` | key templating via `build_function_key` |
| run several DataAccess calls as one commit | `@Transaction()` — `core_lib.connection.transaction_decorator` | innermost decorator; never pass a session |
| fire a host event | `@Observe(event_key=..., observer_name=...)` — `core_lib.observer.observer_decorator` | |
| turn a bare `assert` into a status code | `with StatusCodeAssert(code, msg):` — `core_lib.error_handling.status_code_assert` | context manager |
| call an HTTP API | subclass `ClientBase` — `core_lib.client.client_base` | `_get/_post/_put/_patch/_delete(path, **requests_kwargs)` on one `base_url`; `set_timeout` / `set_headers` / `set_auth`; the `session` is the test boundary — see `core-lib-client` |

**Functions**

| Module | Provides |
|---|---|
| `core_lib.helpers.datetime_utils` | `today/tomorrow/yesterday`, `day_begin/day_end`, `hour_begin/hour_end`, `week_begin/week_end`, `month_begin/month_end`, `year_begin/year_end`, every weekday (`monday`…`sunday`), `midnight`, `age(born)`, `timestamp_to_ms`, `reset_datetime` |
| `core_lib.helpers.parse_utils` | `parse_bool`, `parse_date`, `parse_range`, `parse_comma_separated_list`†, `normalize`, `similarity`, `clean_list`, `float_to_str`, `find_key_by_value`, `fetch_closest_option` |
| `core_lib.helpers.validation` | `is_bool`, `is_int`, `is_float`, `is_email`, `is_url`, `is_int_enum`, `parse_comma_separated_list`, `parse_int_list`, `is_positive_int` (never a bool or a string), `is_blank` (`None` or whitespace text) |
| `core_lib.helpers.credential_cipher` | `CredentialCipher(encryption_key)`: `encrypt(dict)` / `decrypt(token, ttl_seconds=None)`, Fernet over JSON, for a secret kept in a column or a short-lived token. Fernet validates the key itself; its `InvalidToken` needs no wrapper class |
| `core_lib.helpers.string` | `snake_to_camel`, `camel_to_snake`, `any_to_pascal` |
| `core_lib.data_transform.helpers` | `get_dict_attr(obj, 'a.b.c', default)`, `set_dict_attr`, `enum_to_dict` |
| `core_lib.helpers.func_utils` | `build_function_key`, `get_func_parameters_as_dict`, `get_func_parameter_index_by_name` |
| `core_lib.rule_validator.rule_validator` | `RuleValidator` / `ValueRuleValidator` — write-path validation; **never hand-roll a field allow-list** |

† in both `parse_utils` and `validation` — import from `validation`.

**Building blocks (subclass these before writing a mechanism of your own)**

| Need | Use | Notes |
|---|---|---|
| store one object per key, process-wide — and the only place instances of a class are kept, never the class itself | `Registry` / `DefaultRegistry` — `core_lib.registry` | `CoreLib.cache_registry`, `observer_registry`, `connection_factory_registry` and `transaction_scope_registry` are all registries; a per-thread store is a `Registry` over a dict keyed by `threading.get_ident()`, not a `ContextVar` |
| a backend whose SDK has real transactions joins `@Transaction()` | subclass `TransactionalConnectionFactory` / `TransactionalConnection` — `core_lib.connection` | write `create_connection()`, `identity()`, `open()`, `flush()`, `release()` and `end()`; `get()`, `__enter__` and `__exit__` come from the base — see `core-lib-connection` |

`is_int(value)` says whether `int(value)` works, never for a bool (`True` would read as 1): `"14"` and `1.0` pass, for typed input such as the shell prompts. An id from a request body must also be an int itself: `isinstance(value, int) and is_int(value)`. Never hand-write the bool exclusion.

A helper that checks a stored value normalises it first (trim, lower-case) and parses a structured one (a colour, a date) before comparing: a comparison against one spelling misses the others (AGENTS "Writing core-lib code — keep it super simple").

## What core-lib does NOT provide (writing these is correct)

Verified by inventory, so you can stop looking:

- **No decoder.** `result_to_dict` is encode-only — there is no `dict_to_entity`.
- **No get-or-none, and don't write one (operator).** `@NotFoundErrorHandler()` goes the OTHER way (`None` → raise 404). A caller lets that 404 fail up to `@HandleException()` (operator, "Let it fail" in `AGENTS.md`): never a catch to return `None`, never a `find_*` / `row_or_none` helper. Only a find-or-create, where the absence starts a write, catches it inline, and **only** 404 — a bare `except StatusCodeException:` also swallows a 409, turning a real answer into "not found":
  ```python
  try:
      user = user_service.get_by_email(email)
  except StatusCodeException as error:
      # No user of this email yet: create one. Any other error is a real one.
      if error.status_code != HTTPStatus.NOT_FOUND:
          raise
      user = user_service.create(email)
  ```
- **No argument-guard helper.** `core_lib.helpers.validation` answers True or False and never raises; `StatusCodeAssert` maps `AssertionError`, it does not check arguments. The guard that raises `ValueError` is the lib's own, over `is_positive_int` / `is_blank` (`argument_helper.py`, §6).
- **No transient-default mixin**, and do not write one — a column `default=` fires at INSERT by design (§4).

## Writing a decorator: the function does the job, the decorator only calls it

Write the plain function first, then a decorator that calls it, the way core-lib's own are built:
`@ResultToDict()` → `result_to_dict(value)`, `@HandleException()` → `handle_exception(func, *args)`,
`@RequireLogin()` → `require_login(policies, view, *view_args)`. A unit test then calls the function with plain
inputs, and any caller (a job, a script, code that already holds the value) uses it without the decorator.

`@Cache(...)` is the older shape. Its parts work without it: `build_function_key(...)` for the key, and the handler
from `CoreLib.cache_registry.get(handler_name)` for `get` / `set` / `delete`. But its get-or-compute branch sits in
the wrapper, so do not copy that part.

The decorator passes the decorated call's arguments to the function **as they came**, plus its own options. Any
branch, check, binding or reshaping left in the wrapper is logic a direct call never gets:

```python
# WRONG: the decorator takes the request out and the function puts it back, so one branch is written twice
def __wrapper(*args, **kwargs):
    if server_type == DJANGO:
        request, args = args[0], args[1:]
    elif server_type == FASTAPI:
        request = kwargs.pop('request')
    return require_login(request, self.policies, func, *args, **kwargs)

# RIGHT: the function finds the request in the arguments it was given
def __wrapper(*args, **kwargs):
    return require_login(self.policies, func, *args, **kwargs)
```

**The check:** the wrapper body is one call to the function. An `if`, a check, a `with`, or an argument taken apart
moves into the function.

## Adding a helper to core-lib itself

core-lib is agnostic of products AND of the libraries built on it (AGENTS "this library is AGNOSTIC"). A helper
goes into `core_lib` only if every library could use it unchanged — a decorator, a converter, a validator of a
general format. It never names or imports a `*-core-lib`, and never carries one library's or one product's domain;
those go in that library or that product.

## Library or host? Decide before you write it

A helper about the data a `*-core-lib` stores — a value's shape, its validity, its encoding — belongs in that
library, public, even if one host is its only caller today. Ask: **would a second host storing the same thing need
it?** If yes, write it in the library; the host calls it and keeps only its own policy (the status it answers, what
it logs). A rule every write of the row must obey runs inside the library's own write method, never in the host's
service before it (operator; core-lib-service skill). What the host owns (option lists, key names, thresholds) comes in as a parameter. Written in the host,
the next product re-implements it and the copies drift (AGENTS "The other direction: the library owns the rules
about its own data"). Example: matching given strings in text is pii-core-lib's (`scrub(strings_to_scrub=)`, named for what
it does, never for what the host passes); which strings (the client's own names) and on which screen is the host's.

Already written in one host and now needed by a second? Move it into the library and point both at it, never a
copy; the first host keeps working, with a thin wrapper only for what it alone adds (same AGENTS section).

## A new helper goes where every caller can reach it (operator)

Before you write a helper, find every place that could use it: grep the verb and the shape of the data in the library
and the hosts. Then put it where ALL of them can import it (the library's `helpers.py`, the host's shared helper file),
never in the first caller's file or folder. Reading the other places only tells you where it belongs: do NOT edit
those callers to adopt it in this task (a task changes what it was asked to). Name them in the summary so the operator
can fold them in. A helper written next to its only caller today is a copy the next caller re-writes.

## Where a lib-local helper goes

`<name>_core_lib/helpers.py`, at the **library root**, when a DataAccess needs
it too — importing it from `service/` would invert the dependency. Used by
services only, it is ONE `service/<topic>_helper.py` grouping the related
functions (`argument_helper.py`) — never one function per file, never a bare
`helper.py` (AGENTS §6.1). A constant the helpers read sits at the top of that
file, right after the imports (AGENTS "Constants live at the top of the file").

## Traps when adopting `result_to_dict`

- **It only converts values INSIDE a structure.** `result_to_dict(a_datetime)`
  returns the datetime unchanged; `result_to_dict({'x': a_datetime})` returns
  the epoch float. So a hand-built dict is converted by decorating the METHOD
  with `@ResultToDict()` — not by calling the function on each field.
- **It re-keys a dict through `str(key)`.** A `class K(str, Enum)` member used
  as a dict key becomes the literal `'K.MEMBER'`. Build such dicts with
  `K.MEMBER.value`; reads by member still work, because the hashes match.

## Checklist

0. Writing it in a host? If it is about a library's own data, it goes in that library ("Library or host?" above).
1. Name the behaviour you need in one phrase ("entity → dict", "missing row → None").
2. Search the table above and the lib's own `AGENTS.md` Helper map; then
   `grep -rn "def <verb>" <core-lib>/core_lib/`.
3. If it exists — call it. If it exists at 80% — call it and add the 20%. Before adding the 20% or a new helper, list who
   else could call it and place it where they all can ("A new helper goes where every caller can reach it").
4. If it genuinely does not — write it in `helpers.py` at the library root,
   record in the docstring that you checked and what was missing, and add its
   line to the lib's Helper map (AGENTS "Every lib keeps a helper map").
5. Before saying the task is done, run the check of "No repeated logic" above on the whole change.
