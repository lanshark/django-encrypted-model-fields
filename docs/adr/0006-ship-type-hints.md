# ADR 0006: Ship Type Hints (py.typed)

## Status

Accepted (2026-12-12)

## Date

2026-12-12

## Context

About half of the package's functions were annotated, and it did not ship a
`py.typed` marker, so type checkers ignored its annotations: projects using mypy or
pyright saw `Any` for everything imported from it. Shipping `py.typed` (PEP 561) is a
promise that the annotations are complete and correct, so they need a checker in the
development loop. Django's own types come from `django-stubs`, which also has a mypy
plugin that types model field attributes.

## Decision

- Ship `encrypted_model_fields/py.typed` and the `Typing :: Typed` classifier from
  1.1.0.
- Annotate the whole package and check it with mypy and the django-stubs plugin in
  strict mode. Both are development dependencies only. A local pre-commit hook runs
  mypy, so CI's lint job (which runs pre-commit) runs it too.
- Pin user-visible types with `assert_type()` checks in `testapp/typing_checks.py`,
  which mypy checks; the rest of the tests are not type checked.
- Mixins used only with Django classes get those classes as bases for type checkers
  only (`if TYPE_CHECKING:`), so runtime classes are unchanged.
- Versioning (amends `0005-public-api-and-versioning.md`): annotations of public
  names are public API. A minor release may make them more precise (narrower return
  types, wider parameter types, fixing an annotation that did not match the runtime
  behavior); removing or incompatibly changing what a public name accepts at runtime
  still needs a major release. A change that only makes a user's type check report
  a new error, where the code was already wrong at runtime, is not breaking.

## Consequences

- Users' type checkers see the field value types (for example `bytes` for
  `EncryptedBinaryField`) and the signatures of `encrypt_str()`, `mask()`, and the
  admin mixin.
- Contributors must keep strict mypy passing; django-stubs and mypy upgrades can
  bring new errors, handled like any lint update.
- The django-stubs plugin needs Django settings, so the hook uses the test settings.

## Alternatives Considered

- pyright: fast and strict, but has no Django plugin; model field attribute types
  and Django's dynamic APIs need the django-stubs mypy plugin to check well.
- Annotate without `py.typed`: annotations stay invisible to users, and nothing
  keeps them correct.
- Non-strict mypy: lets unannotated functions through, which a typed package cannot
  promise.
