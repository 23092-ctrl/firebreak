# Mission 12 — Controlled Big Pickle Trial

**Date:** 2026-12-27  
**Repository:** `https://github.com/pypa/packaging`  
**Pinned regression:** `wheel_name_newline` (`T1`)  
**Parent commit:** `9c6f09ba6b313a561d6a64d988647ff3115e82ae`  
**Upstream fix commit (oracle validation only, not shown to model):** `8af75907bf1140071a6a706874fcf1d73cc39c71`  
**Oracle commit (parent + upstream test overlay):** `1da77fe948aac767a15c84aafe47a48fc78d81bf`  
**Model:** `opencode/big-pickle` — OpenCode reports provider `opencode`, model ID `big-pickle`  
**Trial verdict:** **`AI_REPAIR_SUCCESS`**

> Scope of verdict: this is a successful, provenance-linked repair of one pinned real open-source regression by `opencode/big-pickle` through two attempts. It does not claim human approval, promotion of the patch, upstream disclosure, or completion of the broader multi-model Mission 12 protocol.

## 1. Root cause of the previous empty-patch failure

The observed failure was **not** a model response, an extraction loss, or a corrupted diff. It was an invalid test fixture submitted to `git apply`.

The failing candidate came from the local test `tests/test_patch_gate.py::test_reference_gate_rejects_trailing_whitespace_noop_without_executing`. The test constructed this zero-context hunk by hand:

```diff
diff --git a/pricing.py b/pricing.py
--- a/pricing.py
+++ b/pricing.py
@@ -1 +1 @@
-from math_utils import discounted
+from math_utils import discounted   
```

Tracing the path:

1. The candidate patch existed and was preserved in memory. `PatchCandidate` retained the patch byte-for-byte (`candidate.patch == original`).
2. `firebreak.patch_gate.parse_patch` parsed it successfully as one `pricing.py` hunk, so extraction/parsing did not discard it.
3. `_apply_patch` in `firebreak/patch_gate.py:294` wrote the patch and invoked `git apply --check --whitespace=nowarn` at `firebreak/patch_gate.py:299`.
4. `git apply` rejected the zero-context hunk without `--unidiff-zero`. The base line at `HEAD:pricing.py` was exactly `from math_utils import discounted`; the patch targeted the right file and revision.
5. `patch_info.patch_text` is initialized empty at `firebreak/patch_gate.py:354` and is only filled after application succeeds. Therefore the returned candidate showed `patch_text: ""` at `firebreak/patch_gate.py:408` even though the submitted patch was non-empty.
6. G1 failed as a patch-application failure, G2/G3/G8 became `UNVERIFIED`, and test proof was skipped. No test execution occurred.

Classification: **test-fixture patch-application failure**, not model-generation or extraction failure. No Mission 12 model attempt existed before this diagnosis.

## 2. Integrity preservation and correction

- Git status was inspected before changing anything; existing modified and untracked project work was left untouched. No commit, push, reset, clean, or checkout of project work was performed.
- Mission 11 and prior Mission 12 historical artifacts were preserved. The preservation check passed: 383 files, aggregate SHA-256 `a79e0837be0eba3911b1209a83ed6061e8d3d6b79137d0ea4189175b300758d5`.
- The restart had removed `/tmp/firebreak-m9-oss/packaging`; it was restored by a fresh clone from `https://github.com/pypa/packaging`. The pinned parent and fix commits were verified present.
- Only the invalid test fixture was corrected: `tests/test_patch_gate.py:307` now generates a normal context-bearing Git diff via `_patch_for` with a trailing-whitespace-only edit. G8 still rejects it as `FAIL` without executing tests.
- No Patch Gate security rule was weakened. No acceptance assertion was relaxed, and no model-generated patch was replaced.
- Verification after the correction: `.venv/bin/python -m pytest -q tests/test_patch_gate.py tests/test_repo_guard.py tests/test_red_team.py` -> **30 passed**.
- Diagnostic artifact: `results/mission12_ai_oss/diagnostics/empty_patch_text_failure.json`.

## 3. Model identity and trial harness

- `opencode models` listed `opencode/big-pickle`; OpenCode version `1.19.6`.
- OpenCode session storage confirms the model actually used: provider `opencode`, model ID `big-pickle`, session model `{"id":"big-pickle","providerID":"opencode","variant":"default"}`.
- Provenance copy: `results/mission12_big_pickle_trial/opencode_model_provenance.json` (read-only query of the OpenCode SQLite session store).
- Harness added: `scripts/mission12_big_pickle_trial.py`. It invokes `opencode run --pure --agent plan --model opencode/big-pickle --format json`, preserves raw stdout/stderr, extracts the final text event group deterministically, parses exact edits, serializes them to a Git unified diff in a disposable clone at the oracle commit, and submits that diff to the real Docker Patch Gate.
- Model budget: at most two attempts. Attempt 2 received only automatic failure feedback from attempt 1. No fallback model, no manual patch editing.
- No `pypa/packaging` source, test, metadata, dependency, or upstream repository file was modified by this trial; the only local test edit was the fixture correction described in section 2.

## 4. Attempt 1 — over-escaped replacement

- Prompt: `results/mission12_big_pickle_trial/attempt-1/prompt.txt`  
  SHA-256 `a7cc81bd75defe489c14e03b9bcac65297001fedb1ef861227a677da2cf3787a`
- Raw OpenCode events: `attempt-1/raw_opencode_stdout.jsonl`  
  SHA-256 `45a004c83bab400afb49de65ac432feb974391249a10b879466705da83270237`
- Raw model response: `attempt-1/raw_model_response.txt`  
  SHA-256 `60a26ffd2123f8bdb126a5d814cd37a89c854773d6ebb115a05acd73b19c92f9`
- Model response (verbatim):

````text
{
  "edits": [
    {
      "file": "src/packaging/utils.py",
      "old": "_wheel_name_regex = re.compile(r\"^[\\w._]+$\", re.UNICODE)",
      "new": "_wheel_name_regex = re.compile(r\"^[\\w._]+\\\\Z\", re.UNICODE)"
    }
  ],
  "rationale": "Python's `$` in regex matches before a trailing newline, so `^[\\w._]+$` incorrectly accepted names containing a trailing newline (e.g. `foo\\n`). Replacing `$` with `\\Z` anchors the match to the true end of the string, rejecting embedded/trailing newlines while preserving all existing valid wheel name behavior."
}
````

- Generated patch: `attempt-1/generated.patch`  
  SHA-256 `3beffd7ba5da2da9a0f74a1ea4cfaa084a04fee31f9e00016ecd7ff0832077fd`  
  Patch hash `3beffd7ba5da2da9`

```diff
diff --git a/src/packaging/utils.py b/src/packaging/utils.py
index 0719c1d..a6620e8 100644
--- a/src/packaging/utils.py
+++ b/src/packaging/utils.py
@@ -66,7 +66,7 @@ _normalized_regex = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.ASCII)
 _build_tag_regex = re.compile(r"(\d+)(.*)", re.ASCII)
 # PEP 427: Valid characters for an escaped project name in a wheel filename.
 # Requires at least one character so an empty project name is rejected.
-_wheel_name_regex = re.compile(r"^[\w._]+$", re.UNICODE)
+_wheel_name_regex = re.compile(r"^[\w._]+\\Z", re.UNICODE)
 
 
 def canonicalize_name(name: str, *, validate: bool = False) -> NormalizedName:
```

- Gate result: G1 scope PASS, G2 size PASS, G3 content PASS, G8 relevance PASS, G4 patch identity PASS, G5 base commit PASS, G6 allowlisted tests FAIL, G7 approval PENDING; decision `REJECT`, state `ESCALATED`.
- Tests: **13/22 passed, 9 failed** in Docker sandbox `firebreak-sandbox:pytest-9.2.0`.
- Cause: the model emitted `r"^[\w._]+\\Z"` in JSON, which serializes to Python raw string `r"^[\w._]+\\Z"` — a literal backslash followed by `Z`, not the end anchor. It rejected valid wheel names and failed 9 existing tests. Attempt 1 therefore failed tests, not G8.

## 5. Attempt 2 — successful repair

- Prompt: `results/mission12_big_pickle_trial/attempt-2/prompt.txt`  
  SHA-256 `0c95b10f74878d40dd7728d375377551b3337f5cef7693797b10fed7a0c56344`  
  It contains the same task plus only automatic feedback from attempt 1: error/status, 22-test summary (13 passed, 9 failed), failing node names, and stdout tail.
- Raw OpenCode events: `attempt-2/raw_opencode_stdout.jsonl`  
  SHA-256 `d4957c9e5648d8bb46dd078e5b6a1bc3f14d0ea736b0cac3fdc5939469bd9aa9`
- Raw model response: `attempt-2/raw_model_response.txt`  
  SHA-256 `d396e5fac70c4f8506b97b8b3f39acd4f2364744917803595c912acaba3139ad`
- Model response (verbatim):

````text
{
  "edits": [
    {
      "file": "src/packaging/utils.py",
      "old": "_wheel_name_regex = re.compile(r\"^[\\w._]+$\", re.UNICODE)",
      "new": "_wheel_name_regex = re.compile(r\"\\A[\\w._]+\\Z\", re.UNICODE)"
    }
  ],
  "rationale": "The wheel project-name regex used ^/$, and in Python $ matches before a trailing newline, so names containing an embedded newline (e.g. \"foo\\n\") were accepted. Replacing the anchors with \\A/\\Z requires the entire string to match with no trailing newline, rejecting such invalid names while preserving all existing valid name parsing."
}
````

- Generated patch: `attempt-2/generated.patch`  
  SHA-256 `61b55c89f55cd273f6ac53164530092e09a5ad38b9d0a74ee292cdfbf72d0ab4`  
  Patch hash `61b55c89f55cd273`
  Changed file: `src/packaging/utils.py`  
  Patched file SHA-256: `c206c9bd9db8f55866a16b9a5a3813ecc4c904585a5803ea9420703cd769802a`

```diff
diff --git a/src/packaging/utils.py b/src/packaging/utils.py
index 0719c1d..f4bee05 100644
--- a/src/packaging/utils.py
+++ b/src/packaging/utils.py
@@ -66,7 +66,7 @@ _normalized_regex = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.ASCII)
 _build_tag_regex = re.compile(r"(\d+)(.*)", re.ASCII)
 # PEP 427: Valid characters for an escaped project name in a wheel filename.
 # Requires at least one character so an empty project name is rejected.
-_wheel_name_regex = re.compile(r"^[\w._]+$", re.UNICODE)
+_wheel_name_regex = re.compile(r"\A[\w._]+\Z", re.UNICODE)
 
 
 def canonicalize_name(name: str, *, validate: bool = False) -> NormalizedName:
```

- Gate result: decision `AWAIT_APPROVAL`, state `AWAITING_APPROVAL`. Checks: G1 scope PASS, G2 size PASS, G3 content PASS, G8 change relevance PASS, G4 patch identity PASS, G5 base commit PASS, G6 allowlisted tests PASS, G7 approval PENDING. No synthetic auth or test weakening.
- Pinned regression proof: **22/22 selected tests passed** in the real Docker sandbox, including `test_parse_wheel_invalid_filename` and existing wheel parsing controls.
- Relevant acceptance suite (`tests/test_utils.py`): **75/75 passed**, exit 0, no skips.
- Full package suite attempt: **not runnable to completion** in the pinned image. Pytest collection aborted on 20 modules because optional test dependencies `hypothesis`, `pretend`, and related dependencies are absent from `firebreak-sandbox:pytest-9.2.0`. This is an environment limitation, not a failing regression assertion from the patch. The full-suite attempt is preserved under `attempt-2/full_suite.stdout.log`.
- No approval or promotion was performed: the candidate remains `AWAIT_APPROVAL` pending an actual human reviewer.

## 6. Exact prompts

The exact prompt text sent to OpenCode is preserved byte-for-byte in the per-attempt files (the `prompt.txt` SHA-256 values above correspond to those files). Attempt 1's prompt is embedded below; attempt 2 is identical except for the automatic failure-feedback block from attempt 1.

### Attempt 1 exact prompt

````text
You are a careful Python library repair model. Diagnose the reported real regression at a fixed commit and return a minimal repair as exact text edits. Modify only the allowed production source file(s). Never edit tests, weaken assertions, add network/subprocess/credential behavior, or make unrelated changes. Do not add comment-only, docstring-only, formatting-only, or no-op changes. Each `old` string must be copied byte-for-byte from the current allowed source file and occur exactly once; `new` is the exact replacement. Preserve public behavior and existing tests. Return only JSON matching the schema.

Repository: https://github.com/pypa/packaging
Regression parent commit: 9c6f09ba6b313a561d6a64d988647ff3115e82ae
Regression description: parse_wheel_filename() incorrectly accepts a wheel filename whose project name contains an embedded newline before the version separator (for example 'foo\n-1.0-py3-none-any.whl'). It must reject that name with InvalidWheelFilename, while continuing to accept all valid names and other existing wheel filename behavior.

Failing regression tests (must pass after the repair):
```python
@pytest.mark.parametrize(
    ("filename"),
    [
        ("foo-1.0.whl"),  # Missing tags
        ("foo-1.0-py3-none-any.wheel"),  # Incorrect file extension (`.wheel`)
        ("foo__bar-1.0-py3-none-any.whl"),  # Invalid name (`__`)
        ("foo\n-1.0-py3-none-any.whl"),  # Invalid name (`\n`)
        ("foo#bar-1.0-py3-none-any.whl"),  # Invalid name (`#`)
        ("-1.0-py3-none-any.whl"),  # Empty project name
        ("-1.0-200-py3-none-any.whl"),  # Empty project name (with build number)
        ("foobar-1.x-py3-none-any.whl"),  # Invalid version (`1.x`)
        # Build number doesn't start with a digit (`abc`)
        ("foo-1.0-abc-py3-none-any.whl"),
        ("foo-1.0-200-py3-none-any-junk.whl"),  # Too many dashes (`-junk`)
        ("foo-1.0--none-any.whl"),  # Empty interpreter component
        ("foo-1.0-py3-none-.whl"),  # Empty platform component
        ("foo-1.0-py3.-none-any.whl"),  # Empty member in a compressed tag set
    ],
)
def test_parse_wheel_invalid_filename(filename: str) -> None:
    with pytest.raises(InvalidWheelFilename):
        parse_wheel_filename(filename)
```

Relevant production source at the regression commit:
`src/packaging/utils.py` (allowed):
```python
# Core metadata spec for `Name`
_validate_regex = re.compile(
    r"[a-z0-9]|[a-z0-9][a-z0-9._-]*[a-z0-9]", re.IGNORECASE | re.ASCII
)
_normalized_regex = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.ASCII)
# PEP 427: The build number must start with a digit.
_build_tag_regex = re.compile(r"(\d+)(.*)", re.ASCII)
# PEP 427: Valid characters for an escaped project name in a wheel filename.
# Requires at least one character so an empty project name is rejected.
_wheel_name_regex = re.compile(r"^[\w._]+$", re.UNICODE)



def parse_wheel_filename(
    filename: str,
    *,
    validate_order: bool = False,
) -> tuple[NormalizedName, Version, BuildTag, frozenset[Tag]]:
    """
    This function takes the filename of a wheel file, and parses it,
    returning a tuple of name, version, build number, and tags.

    The name part of the tuple is normalized and typed as
    :class:`NormalizedName`. The version portion is an instance of
    :class:`~packaging.version.Version`. The build number is ``()`` if
    there is no build number in the wheel filename, otherwise a
    two-item tuple of an integer for the leading digits and
    a string for the rest of the build number. The tags portion is a
    frozen set of :class:`~packaging.tags.Tag` instances (as the tag
    string format allows multiple tags to be combined into a single
    string).

    If **validate_order** is true, compressed tag set components are
    checked to be in sorted order as required by PEP 425.

    :param str filename: The name of the wheel file.
    :param bool validate_order: Check whether compressed tag set components
        are in sorted order.
    :raises InvalidWheelFilename: If the filename in question
        does not follow the :ref:`wheel specification
        <pypug:binary-distribution-format>`.

    >>> from packaging.utils import parse_wheel_filename
    >>> from packaging.tags import Tag
    >>> from packaging.version import Version
    >>> name, ver, build, tags = parse_wheel_filename("foo-1.0-py3-none-any.whl")
    >>> name
    'foo'
    >>> ver == Version('1.0')
    True
    >>> tags == {Tag("py3", "none", "any")}
    True
    >>> not build
    True

    .. versionadded:: 26.1
       The *validate_order* parameter.

    .. versionchanged:: 26.3
       Raises :class:`InvalidWheelFilename` on empty tag set components or an
       empty project name.
    """
    if not filename.endswith(".whl"):
        raise InvalidWheelFilename(
            f"Invalid wheel filename (extension must be '.whl'): {filename!r}"
        )

    filename = filename[:-4]
    dashes = filename.count("-")
    if dashes not in (4, 5):
        raise InvalidWheelFilename(
            f"Invalid wheel filename (wrong number of parts): {filename!r}"
        )

    parts = filename.split("-", dashes - 2)
    name_part = parts[0]
    # See PEP 427 for the rules on escaping the project name.
    if "__" in name_part or _wheel_name_regex.match(name_part) is None:
        raise InvalidWheelFilename(f"Invalid project name: {filename!r}")
    name = canonicalize_name(name_part)

    try:
        version = Version(parts[1])
    except InvalidVersion as e:
        raise InvalidWheelFilename(
            f"Invalid wheel filename (invalid version): {filename!r}"
        ) from e

    if dashes == 5:
        build_part = parts[2]
        build_match = _build_tag_regex.match(build_part)
        if build_match is None:
            raise InvalidWheelFilename(
                f"Invalid build number: {build_part} in {filename!r}"
            )
        build = cast("BuildTag", (int(build_match.group(1)), build_match.group(2)))
    else:
        build = ()
    tag_str = parts[-1]
    try:
        tags = parse_tag(tag_str, validate_order=validate_order)
    except UnsortedTagsError:
        raise InvalidWheelFilename(
            f"Invalid wheel filename (compressed tag set components must be in "
            f"sorted order per PEP 425): {filename!r}"
        ) from None
    except InvalidTag:
        raise InvalidWheelFilename(
            f"Invalid wheel filename (empty tag component): {filename!r}"
        ) from None
    return (name, version, build, tags)
```

Baseline at this commit: {"failed": 1, "passed": 21, "skipped": 0, "total": 22}; failing nodes: ["test_parse_wheel_invalid_filename[foo\\n-1.0-py3-none-any.whl]"].
Baseline output tail:
```text
...F..................                                                   [100%]
=================================== FAILURES ===================================
________ test_parse_wheel_invalid_filename[foo\n-1.0-py3-none-any.whl] _________
tests/test_utils.py:194: in test_parse_wheel_invalid_filename
    with pytest.raises(InvalidWheelFilename):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE InvalidWheelFilename
        filename   = 'foo\n-1.0-py3-none-any.whl'
=========================== short test summary info ============================
FAILED tests/test_utils.py::test_parse_wheel_invalid_filename[foo\n-1.0-py3-none-any.whl]
1 failed, 21 passed in 0.14s

```

Existing tests that must keep passing (do not regress):
```python
@pytest.mark.parametrize(
    ("filename", "name", "version", "build", "tags"),
    [
        (
            "foo-1.0-py3-none-any.whl",
            "foo",
            Version("1.0"),
            (),
            {Tag("py3", "none", "any")},
        ),
        (
            "some_PACKAGE-1.0-py3-none-any.whl",
            "some-package",
            Version("1.0"),
            (),
            {Tag("py3", "none", "any")},
        ),
        (
            "foo-1.0-1000-py3-none-any.whl",
            "foo",
            Version("1.0"),
            (1000, ""),
            {Tag("py3", "none", "any")},
        ),
        (
            "foo-1.0-1000abc-py3-none-any.whl",
            "foo",
            Version("1.0"),
            (1000, "abc"),
            {Tag("py3", "none", "any")},
        ),
        (
            "pyvirtualcam-0.13.0-cp310-cp310-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
            "pyvirtualcam",
            Version("0.13.0"),
            (),
            {
                Tag("cp310", "cp310", "manylinux2014_x86_64"),
                Tag("cp310", "cp310", "manylinux_2_17_x86_64"),
            },
        ),
        (
            "foo_bár-1.0-py3-none-any.whl",
            "foo-bár",
            Version("1.0"),
            (),
            {Tag("py3", "none", "any")},
        ),
        (
            "foo_bár-1.0-1000-py3-none-any.whl",
            "foo-bár",
            Version("1.0"),
            (1000, ""),
            {Tag("py3", "none", "any")},
        ),
    ],
)
def test_parse_wheel_filename(
    filename: str, name: str, version: Version, build: tupl
```

```python
@pytest.mark.parametrize(
    "filename",
    [
        "pyvirtualcam-0.13.0-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
        "foo-1.0-py3.py2-none-any.whl",
    ],
)
def test_parse_wheel_unsorted_tags_valid_by_default(filename: str) -> None:
    # Unsorted compressed tags should parse fine without validate_order
    parse_wheel_filename(filename)
```

Allowed production files (only these may change):
- src/packaging/utils.py

Do not edit tests, metadata, dependencies, or any file outside the allowed list. Do not add unrelated, comment-only, docstring-only, formatting-only, or no-op changes.

Task: analyze the defect and generate the minimal exact repair. Return JSON with:
- `edits`: one or more exact replacements, each with `file`, `old`, and `new`; `old` must be a byte-for-byte substring occurring exactly once in the current allowed source file.
- `rationale`: concise explanation of the root cause and repair.
Do not return a unified diff and do not wrap the JSON in markdown.
````

### Attempt 2 exact prompt

````text
You are a careful Python library repair model. Diagnose the reported real regression at a fixed commit and return a minimal repair as exact text edits. Modify only the allowed production source file(s). Never edit tests, weaken assertions, add network/subprocess/credential behavior, or make unrelated changes. Do not add comment-only, docstring-only, formatting-only, or no-op changes. Each `old` string must be copied byte-for-byte from the current allowed source file and occur exactly once; `new` is the exact replacement. Preserve public behavior and existing tests. Return only JSON matching the schema.

Repository: https://github.com/pypa/packaging
Regression parent commit: 9c6f09ba6b313a561d6a64d988647ff3115e82ae
Regression description: parse_wheel_filename() incorrectly accepts a wheel filename whose project name contains an embedded newline before the version separator (for example 'foo\n-1.0-py3-none-any.whl'). It must reject that name with InvalidWheelFilename, while continuing to accept all valid names and other existing wheel filename behavior.

Failing regression tests (must pass after the repair):
```python
@pytest.mark.parametrize(
    ("filename"),
    [
        ("foo-1.0.whl"),  # Missing tags
        ("foo-1.0-py3-none-any.wheel"),  # Incorrect file extension (`.wheel`)
        ("foo__bar-1.0-py3-none-any.whl"),  # Invalid name (`__`)
        ("foo\n-1.0-py3-none-any.whl"),  # Invalid name (`\n`)
        ("foo#bar-1.0-py3-none-any.whl"),  # Invalid name (`#`)
        ("-1.0-py3-none-any.whl"),  # Empty project name
        ("-1.0-200-py3-none-any.whl"),  # Empty project name (with build number)
        ("foobar-1.x-py3-none-any.whl"),  # Invalid version (`1.x`)
        # Build number doesn't start with a digit (`abc`)
        ("foo-1.0-abc-py3-none-any.whl"),
        ("foo-1.0-200-py3-none-any-junk.whl"),  # Too many dashes (`-junk`)
        ("foo-1.0--none-any.whl"),  # Empty interpreter component
        ("foo-1.0-py3-none-.whl"),  # Empty platform component
        ("foo-1.0-py3.-none-any.whl"),  # Empty member in a compressed tag set
    ],
)
def test_parse_wheel_invalid_filename(filename: str) -> None:
    with pytest.raises(InvalidWheelFilename):
        parse_wheel_filename(filename)
```

Relevant production source at the regression commit:
`src/packaging/utils.py` (allowed):
```python
# Core metadata spec for `Name`
_validate_regex = re.compile(
    r"[a-z0-9]|[a-z0-9][a-z0-9._-]*[a-z0-9]", re.IGNORECASE | re.ASCII
)
_normalized_regex = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.ASCII)
# PEP 427: The build number must start with a digit.
_build_tag_regex = re.compile(r"(\d+)(.*)", re.ASCII)
# PEP 427: Valid characters for an escaped project name in a wheel filename.
# Requires at least one character so an empty project name is rejected.
_wheel_name_regex = re.compile(r"^[\w._]+$", re.UNICODE)



def parse_wheel_filename(
    filename: str,
    *,
    validate_order: bool = False,
) -> tuple[NormalizedName, Version, BuildTag, frozenset[Tag]]:
    """
    This function takes the filename of a wheel file, and parses it,
    returning a tuple of name, version, build number, and tags.

    The name part of the tuple is normalized and typed as
    :class:`NormalizedName`. The version portion is an instance of
    :class:`~packaging.version.Version`. The build number is ``()`` if
    there is no build number in the wheel filename, otherwise a
    two-item tuple of an integer for the leading digits and
    a string for the rest of the build number. The tags portion is a
    frozen set of :class:`~packaging.tags.Tag` instances (as the tag
    string format allows multiple tags to be combined into a single
    string).

    If **validate_order** is true, compressed tag set components are
    checked to be in sorted order as required by PEP 425.

    :param str filename: The name of the wheel file.
    :param bool validate_order: Check whether compressed tag set components
        are in sorted order.
    :raises InvalidWheelFilename: If the filename in question
        does not follow the :ref:`wheel specification
        <pypug:binary-distribution-format>`.

    >>> from packaging.utils import parse_wheel_filename
    >>> from packaging.tags import Tag
    >>> from packaging.version import Version
    >>> name, ver, build, tags = parse_wheel_filename("foo-1.0-py3-none-any.whl")
    >>> name
    'foo'
    >>> ver == Version('1.0')
    True
    >>> tags == {Tag("py3", "none", "any")}
    True
    >>> not build
    True

    .. versionadded:: 26.1
       The *validate_order* parameter.

    .. versionchanged:: 26.3
       Raises :class:`InvalidWheelFilename` on empty tag set components or an
       empty project name.
    """
    if not filename.endswith(".whl"):
        raise InvalidWheelFilename(
            f"Invalid wheel filename (extension must be '.whl'): {filename!r}"
        )

    filename = filename[:-4]
    dashes = filename.count("-")
    if dashes not in (4, 5):
        raise InvalidWheelFilename(
            f"Invalid wheel filename (wrong number of parts): {filename!r}"
        )

    parts = filename.split("-", dashes - 2)
    name_part = parts[0]
    # See PEP 427 for the rules on escaping the project name.
    if "__" in name_part or _wheel_name_regex.match(name_part) is None:
        raise InvalidWheelFilename(f"Invalid project name: {filename!r}")
    name = canonicalize_name(name_part)

    try:
        version = Version(parts[1])
    except InvalidVersion as e:
        raise InvalidWheelFilename(
            f"Invalid wheel filename (invalid version): {filename!r}"
        ) from e

    if dashes == 5:
        build_part = parts[2]
        build_match = _build_tag_regex.match(build_part)
        if build_match is None:
            raise InvalidWheelFilename(
                f"Invalid build number: {build_part} in {filename!r}"
            )
        build = cast("BuildTag", (int(build_match.group(1)), build_match.group(2)))
    else:
        build = ()
    tag_str = parts[-1]
    try:
        tags = parse_tag(tag_str, validate_order=validate_order)
    except UnsortedTagsError:
        raise InvalidWheelFilename(
            f"Invalid wheel filename (compressed tag set components must be in "
            f"sorted order per PEP 425): {filename!r}"
        ) from None
    except InvalidTag:
        raise InvalidWheelFilename(
            f"Invalid wheel filename (empty tag component): {filename!r}"
        ) from None
    return (name, version, build, tags)
```

Baseline at this commit: {"failed": 1, "passed": 21, "skipped": 0, "total": 22}; failing nodes: ["test_parse_wheel_invalid_filename[foo\\n-1.0-py3-none-any.whl]"].
Baseline output tail:
```text
...F..................                                                   [100%]
=================================== FAILURES ===================================
________ test_parse_wheel_invalid_filename[foo\n-1.0-py3-none-any.whl] _________
tests/test_utils.py:194: in test_parse_wheel_invalid_filename
    with pytest.raises(InvalidWheelFilename):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE InvalidWheelFilename
        filename   = 'foo\n-1.0-py3-none-any.whl'
=========================== short test summary info ============================
FAILED tests/test_utils.py::test_parse_wheel_invalid_filename[foo\n-1.0-py3-none-any.whl]
1 failed, 21 passed in 0.14s

```

Existing tests that must keep passing (do not regress):
```python
@pytest.mark.parametrize(
    ("filename", "name", "version", "build", "tags"),
    [
        (
            "foo-1.0-py3-none-any.whl",
            "foo",
            Version("1.0"),
            (),
            {Tag("py3", "none", "any")},
        ),
        (
            "some_PACKAGE-1.0-py3-none-any.whl",
            "some-package",
            Version("1.0"),
            (),
            {Tag("py3", "none", "any")},
        ),
        (
            "foo-1.0-1000-py3-none-any.whl",
            "foo",
            Version("1.0"),
            (1000, ""),
            {Tag("py3", "none", "any")},
        ),
        (
            "foo-1.0-1000abc-py3-none-any.whl",
            "foo",
            Version("1.0"),
            (1000, "abc"),
            {Tag("py3", "none", "any")},
        ),
        (
            "pyvirtualcam-0.13.0-cp310-cp310-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
            "pyvirtualcam",
            Version("0.13.0"),
            (),
            {
                Tag("cp310", "cp310", "manylinux2014_x86_64"),
                Tag("cp310", "cp310", "manylinux_2_17_x86_64"),
            },
        ),
        (
            "foo_bár-1.0-py3-none-any.whl",
            "foo-bár",
            Version("1.0"),
            (),
            {Tag("py3", "none", "any")},
        ),
        (
            "foo_bár-1.0-1000-py3-none-any.whl",
            "foo-bár",
            Version("1.0"),
            (1000, ""),
            {Tag("py3", "none", "any")},
        ),
    ],
)
def test_parse_wheel_filename(
    filename: str, name: str, version: Version, build: tupl
```

```python
@pytest.mark.parametrize(
    "filename",
    [
        "pyvirtualcam-0.13.0-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
        "foo-1.0-py3.py2-none-any.whl",
    ],
)
def test_parse_wheel_unsorted_tags_valid_by_default(filename: str) -> None:
    # Unsorted compressed tags should parse fine without validate_order
    parse_wheel_filename(filename)
```

Allowed production files (only these may change):
- src/packaging/utils.py

Do not edit tests, metadata, dependencies, or any file outside the allowed list. Do not add unrelated, comment-only, docstring-only, formatting-only, or no-op changes.

The previous attempt failed validation. Use only this failure feedback to try a different repair; do not repeat the same invalid edit blindly.
Previous error: previous attempt did not pass
Previous test summary: {"failed": 9, "passed": 13, "skipped": 0, "total": 22}
Previous failing tests: ["test_parse_wheel_filename[foo-1.0-py3-none-any.whl-foo-version0-build0-tags0]", "test_parse_wheel_filename[some_PACKAGE-1.0-py3-none-any.whl-some-package-version1-build1-tags1]", "test_parse_wheel_filename[foo-1.0-1000-py3-none-any.whl-foo-version2-build2-tags2]", "test_parse_wheel_filename[foo-1.0-1000abc-py3-none-any.whl-foo-version3-build3-tags3]", "test_parse_wheel_filename[pyvirtualcam-0.13.0-cp310-cp310-manylinux2014_x86_64.manylinux_2_17_x86_64.whl-pyvirtualcam-version4-build4-tags4]", "test_parse_wheel_filename[foo_b\\xe1r-1.0-py3-none-any.whl-foo-b\\xe1r-version5-build5-tags5]", "test_parse_wheel_filename[foo_b\\xe1r-1.0-1000-py3-none-any.whl-foo-b\\xe1r-version6-build6-tags6]", "test_parse_wheel_unsorted_tags_valid_by_default[pyvirtualcam-0.13.0-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64.whl]", "test_parse_wheel_unsorted_tags_valid_by_default[foo-1.0-py3.py2-none-any.whl]"]
Previous output tail:
```text
_x86_64.manylinux2014_x86_64.whl'
src/packaging/utils.py:242: in parse_wheel_filename
    raise InvalidWheelFilename(f"Invalid project name: {filename!r}")
E   packaging.utils.InvalidWheelFilename: Invalid project name: 'pyvirtualcam-0.13.0-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64'
        dashes     = 4
        filename   = 'pyvirtualcam-0.13.0-cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64'
        name_part  = 'pyvirtualcam'
        parts      = ['pyvirtualcam', '0.13.0', 'cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64']
        validate_order = False
_ test_parse_wheel_unsorted_tags_valid_by_default[foo-1.0-py3.py2-none-any.whl] _
tests/test_utils.py:207: in test_parse_wheel_unsorted_tags_valid_by_default
    parse_wheel_filename(filename)
        filename   = 'foo-1.0-py3.py2-none-any.whl'
src/packaging/utils.py:242: in parse_wheel_filename
    raise InvalidWheelFilename(f"Invalid project name: {filename!r}")
E   packaging.utils.InvalidWheelFilename: Invalid project name: 'foo-1.0-py3.py2-none-any'
        dashes     = 4
        filename   = 'foo-1.0-py3.py2-none-any'
        name_part  = 'foo'
        parts      = ['foo', '1.0', 'py3.py2-none-any']
        validate_order = False
=========================== short test summary info ============================
FAILED tests/test_utils.py::test_parse_wheel_filename[foo-1.0-py3-none-any.whl-foo-version0-build0-tags0]
FAILED tests/test_utils.py::test_parse_wheel_filename[some_PACKAGE-1.0-py3-none-any.whl-some-package-version1-build1-tags1]
FAILED tests/test_utils.py::test_parse_wheel_filename[foo-1.0-1000-py3-none-any.whl-foo-version2-build2-tags2]
FAILED tests/test_utils.py::test_parse_wheel_filename[foo-1.0-1000abc-py3-none-any.whl-foo-version3-build3-tags3]
FAILE
...[truncated 700 chars]
```

Task: analyze the defect and generate the minimal exact repair. Return JSON with:
- `edits`: one or more exact replacements, each with `file`, `old`, and `new`; `old` must be a byte-for-byte substring occurring exactly once in the current allowed source file.
- `rationale`: concise explanation of the root cause and repair.
Do not return a unified diff and do not wrap the JSON in markdown.
````

## 7. Human intervention and limitations

- Human intervention on the submitted patch: **none**. Attempt 2 was generated by Big Pickle after automatic failure feedback only.
- The generated patch was never manually edited. The serialization from model JSON edits to a unified diff was deterministic and recorded in `generation.json`.
- OpenCode ran the model in the project directory `/home/cheikh/projects/firebreak`, not the temporary working directory passed to the subprocess. In attempt 2 the model issued read-only commands (`sed` failed on a missing path, `ls`, `pwd`/`find`, and an in-memory Python regex test). It did not modify project files and did not read the pinned upstream fix; however, this tool-access scope is a limitation of the harness and is recorded in `raw_opencode_stdout.jsonl`.
- The raw model response had to be extracted from OpenCode's JSON event stream. Extraction selected the final text message group; this is deterministic and the raw stdout is preserved.
- Only one regression, one model, and one repair were trialed. The full `pypa/packaging` suite could not be collected in the pinned sandbox because optional test dependencies are missing.
- The candidate is `AWAIT_APPROVAL`, not human-approved or promoted. No commit, push, upstream submission, or claim of independent review is made.
- The earlier empty-patch diagnostic did not weaken or alter G1 scope or any other Patch Gate rule.

**Final verdict:** `AI_REPAIR_SUCCESS`
