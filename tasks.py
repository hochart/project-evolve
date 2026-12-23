TRAIN_TASKS = [
    {
        "id": "train_01_cron_step",
        "tags": ["parsing", "validation"],
        "prompt": "Write `parse_range(expr: str, min_val: int, max_val: int) -> list[int]` that parses a single cron-like field containing comma-separated numbers, ranges (`a-b`), and steps (`a-b/s` or `*/s`). Return sorted unique ints. Raise ValueError for out-of-bounds values, `a > b`, `s <= 0`, or invalid syntax.",
        "test_code": """
import pytest
from solution import parse_range

def test_parse_range():
    assert parse_range("1,3,5", 0, 10) == [1, 3, 5]
    assert parse_range("2-5,4-6", 0, 10) == [2, 3, 4, 5, 6]
    assert parse_range("*/4", 0, 10) == [0, 4, 8]
    assert parse_range("1-7/2", 0, 10) == [1, 3, 5, 7]
    with pytest.raises(ValueError):
        parse_range("5-2", 0, 10)
    with pytest.raises(ValueError):
        parse_range("*/0", 0, 10)
    with pytest.raises(ValueError):
        parse_range("12", 0, 10)
""",
    },
    {
        "id": "train_02_semver_sort",
        "tags": ["parsing", "algorithms"],
        "prompt": "Write `sort_semver(versions: list[str]) -> list[str]` that sorts SemVer strings (`MAJOR.MINOR.PATCH` with optional `-prerelease` and `+build`). Build metadata (`+build`) must be ignored during comparison. Pre-release versions have LOWER precedence than the normal version (e.g., `1.0.0-alpha < 1.0.0`). Numeric identifiers in prerelease compare numerically (`alpha.2 < alpha.10`).",
        "test_code": """
from solution import sort_semver

def test_sort_semver():
    inp = ["1.0.0", "1.0.0-alpha.10", "1.0.0-alpha.2", "1.0.0-alpha", "0.9.9", "1.0.0+build.1"]
    out = sort_semver(inp)
    assert out[0] == "0.9.9"
    assert out[1] == "1.0.0-alpha"
    assert out[2] == "1.0.0-alpha.2"
    assert out[3] == "1.0.0-alpha.10"
    assert set(out[4:]) == {"1.0.0", "1.0.0+build.1"}
""",
    },
    {
        "id": "train_03_lru_cache",
        "tags": ["stateful", "algorithms"],
        "prompt": "Implement class `SimpleLRU` with `__init__(self, capacity: int)`, `get(self, key)`, and `put(self, key, value)`. Raise ValueError if `capacity <= 0`. `get` returns `None` if missing (and marks key as most recently used). `put` updates existing keys without evicting, and evicts the least recently used key when full.",
        "test_code": """
import pytest
from solution import SimpleLRU

def test_lru():
    with pytest.raises(ValueError):
        SimpleLRU(0)
    c = SimpleLRU(2)
    c.put("a", 1)
    c.put("b", 2)
    assert c.get("a") == 1
    c.put("c", 3)
    assert c.get("b") is None
    assert c.get("a") == 1
    assert c.get("c") == 3
""",
    },
    {
        "id": "train_04_csv_line_parser",
        "tags": ["parsing", "edge-cases"],
        "prompt": "Write `parse_csv_line(line: str) -> list[str]` without using Python's `csv` module. Handle quoted fields containing commas, escaped double quotes (`\"\"` inside quotes becomes `\"`), and trailing empty fields (e.g., `a,b,` -> `['a', 'b', '']`). Raise ValueError on unclosed quotes.",
        "test_code": """
import pytest
from solution import parse_csv_line

def test_csv():
    assert parse_csv_line('a,"b,c","d""e",') == ['a', 'b,c', 'd"e', '']
    assert parse_csv_line('') == ['']
    with pytest.raises(ValueError):
        parse_csv_line('a,"unclosed')
""",
    },
    {
        "id": "train_05_token_bucket",
        "tags": ["stateful", "validation"],
        "prompt": "Implement class `TokenBucket` with `__init__(self, capacity: float, refill_rate: float)` and `allow(self, tokens: float, now: float) -> bool`. Raise ValueError if `capacity <= 0`, `refill_rate < 0`, or `tokens < 0`. Tokens refill proportionally to `(now - last_ts) * refill_rate` capped at `capacity`. Reject if `now < last_ts` by raising ValueError. First call starts full at `capacity`.",
        "test_code": """
import pytest
from solution import TokenBucket

def test_bucket():
    b = TokenBucket(capacity=10, refill_rate=2)
    assert b.allow(6, now=0) is True
    assert b.allow(5, now=0) is False
    assert b.allow(5, now=1) is True
    with pytest.raises(ValueError):
        b.allow(1, now=0.5)
    with pytest.raises(ValueError):
        TokenBucket(0, 1)
""",
    },
]

HOLDOUT_TASKS = [
    {
        "id": "holdout_01_duration_parser",
        "tags": ["parsing", "validation"],
        "prompt": "Write `parse_duration(s: str) -> int` converting strings like `'1h30m'`, `'2d 4h 5s'`, `'45m'` into total seconds. Support `d`, `h`, `m`, `s` (case-insensitive). Raise ValueError on empty strings, duplicate units (e.g. `'1h2h'`), negative numbers, or unknown characters.",
        "test_code": """
import pytest
from solution import parse_duration

def test_duration():
    assert parse_duration("1h30m") == 5400
    assert parse_duration("2D 4h 5s") == 187205
    assert parse_duration("0s") == 0
    with pytest.raises(ValueError):
        parse_duration("")
    with pytest.raises(ValueError):
        parse_duration("1h2h")
    with pytest.raises(ValueError):
        parse_duration("-5m")
    with pytest.raises(ValueError):
        parse_duration("10x")
""",
    },
    {
        "id": "holdout_02_ip_version_sort",
        "tags": ["parsing", "algorithms"],
        "prompt": "Write `sort_ipv4(ips: list[str]) -> list[str]` that sorts valid IPv4 addresses numerically by octet (not lexicographically). Raise ValueError if any IP is invalid (wrong octet count, octet outside 0-255, or leading zeros like `'01'`).",
        "test_code": """
import pytest
from solution import sort_ipv4

def test_sort_ipv4():
    assert sort_ipv4(["192.168.1.10", "192.168.1.2", "10.0.0.1"]) == ["10.0.0.1", "192.168.1.2", "192.168.1.10"]
    with pytest.raises(ValueError):
        sort_ipv4(["192.168.1.256"])
    with pytest.raises(ValueError):
        sort_ipv4(["192.168.01.1"])
    with pytest.raises(ValueError):
        sort_ipv4(["1.2.3"])
""",
    },
    {
        "id": "holdout_03_ttl_cache",
        "tags": ["stateful", "validation"],
        "prompt": "Implement class `TTLCache` with `__init__(self, default_ttl: float)`, `set(self, key, value, now: float, ttl: Optional[float] = None)`, and `get(self, key, now: float)`. Raise ValueError if `ttl <= 0` or `default_ttl <= 0`. An item expires when `now >= expires_at`. Expired items return `None`.",
        "test_code": """
import pytest
from solution import TTLCache

def test_ttl():
    with pytest.raises(ValueError):
        TTLCache(0)
    c = TTLCache(default_ttl=10)
    c.set("a", 1, now=0)
    assert c.get("a", now=9.9) == 1
    assert c.get("a", now=10.0) is None
    c.set("b", 2, now=5, ttl=3)
    assert c.get("b", now=7.9) == 2
    assert c.get("b", now=8.0) is None
    with pytest.raises(ValueError):
        c.set("c", 3, now=0, ttl=-1)
""",
    },
    {
        "id": "holdout_04_kv_parser",
        "tags": ["parsing", "edge-cases"],
        "prompt": "Write `parse_kv(line: str) -> dict[str, str]` parsing space-separated `key=value` pairs where values may be double-quoted (supporting spaces and `\\\"` escaped quotes inside). Ignore extra spaces between pairs. Empty string returns `{}`. Raise ValueError on unclosed quotes or tokens missing `=`.",
        "test_code": """
import pytest
from solution import parse_kv

def test_kv():
    assert parse_kv(r'host=localhost msg="hello \\"world\\""  port=8080') == {
        "host": "localhost",
        "msg": 'hello "world"',
        "port": "8080",
    }
    assert parse_kv("") == {}
    with pytest.raises(ValueError):
        parse_kv('a="unclosed')
    with pytest.raises(ValueError):
        parse_kv("broken_token")
""",
    },
    {
        "id": "holdout_05_sliding_rate_limiter",
        "tags": ["stateful", "algorithms"],
        "prompt": "Implement class `SlidingWindowLimiter` with `__init__(self, max_requests: int, window_seconds: float)` and `allow(self, now: float) -> bool`. Raise ValueError if `max_requests <= 0`, `window_seconds <= 0`, or `now < last_now`. Requests strictly older than or equal to `now - window_seconds` fall outside the window.",
        "test_code": """
import pytest
from solution import SlidingWindowLimiter

def test_limiter():
    lim = SlidingWindowLimiter(max_requests=2, window_seconds=10)
    assert lim.allow(0) is True
    assert lim.allow(5) is True
    assert lim.allow(9) is False
    assert lim.allow(10) is True
    assert lim.allow(11) is False
    with pytest.raises(ValueError):
        lim.allow(8)
    with pytest.raises(ValueError):
        SlidingWindowLimiter(0, 10)
""",
    },
]

# --- Phase 2 Expansion: 10 Real-World Backend & Automation Tasks ---

EXTRA_TRAIN_TASKS = [
    {
        "id": "train_06_env_line_parser",
        "tags": ["parsing", "validation"],
        "prompt": (
            "Write `parse_env_line(line: str) -> tuple[str, str] | None` that parses a single `.env` line. "
            "Ignore blank lines and lines starting with `#` (after stripping leading whitespace) by returning None. "
            "Support optional `export ` prefix. Keys must match `[A-Za-z_][A-Za-z0-9_]*`. "
            "Strip surrounding matching single or double quotes from values; unquote `\\n` and `\\\"` inside double quotes only. "
            "Raise ValueError for malformed lines."
        ),
        "test_code": """
import pytest
from solution import parse_env_line

def test_env_line():
    assert parse_env_line("") is None
    assert parse_env_line("   # comment") is None
    assert parse_env_line("FOO=bar") == ("FOO", "bar")
    assert parse_env_line("export API_KEY='abc=123'") == ("API_KEY", "abc=123")
    assert parse_env_line('MSG="hello\\n\\"world\\""') == ("MSG", 'hello\\n"world"')
    with pytest.raises(ValueError):
        parse_env_line("123BAD=val")
    with pytest.raises(ValueError):
        parse_env_line("NO_EQUALS")
""",
    },
    {
        "id": "train_07_semver_compare",
        "tags": ["parsing", "algorithms", "validation"],
        "prompt": (
            "Write `compare_semver(a: str, b: str) -> int` returning -1 if a < b, 0 if a == b, 1 if a > b. "
            "Support `MAJOR.MINOR.PATCH` with optional `-prerelease` (e.g. `1.0.0-alpha.1` < `1.0.0`). "
            "Ignore optional `+build` metadata when comparing. Raise ValueError on invalid semver strings."
        ),
        "test_code": """
import pytest
from solution import compare_semver

def test_semver():
    assert compare_semver("1.0.0", "1.0.0") == 0
    assert compare_semver("1.2.3", "1.10.0") == -1
    assert compare_semver("1.0.0-alpha.1", "1.0.0") == -1
    assert compare_semver("1.0.0-alpha.2", "1.0.0-alpha.10") == -1
    assert compare_semver("1.0.0+build.1", "1.0.0+build.2") == 0
    with pytest.raises(ValueError):
        compare_semver("1.2", "1.2.0")
""",
    },
    {
        "id": "train_08_backoff_schedule",
        "tags": ["algorithms", "stateful", "validation"],
        "prompt": (
            "Write `compute_backoff(attempt: int, base: float = 1.0, cap: float = 30.0, factor: float = 2.0) -> float`. "
            "Attempt is 1-indexed (attempt=1 returns base, attempt=2 returns min(cap, base*factor), etc.). "
            "Raise ValueError if attempt < 1, base <= 0, cap < base, or factor < 1."
        ),
        "test_code": """
import pytest
from solution import compute_backoff

def test_backoff():
    assert compute_backoff(1) == 1.0
    assert compute_backoff(2) == 2.0
    assert compute_backoff(3, base=2.0, cap=10.0, factor=3.0) == 10.0
    with pytest.raises(ValueError):
        compute_backoff(0)
    with pytest.raises(ValueError):
        compute_backoff(1, base=10.0, cap=5.0)
""",
    },
    {
        "id": "train_09_json_path_get",
        "tags": ["parsing", "algorithms"],
        "prompt": (
            "Write `get_path(data: dict | list, path: str, default=None)` that navigates dot-separated keys "
            "and integer list indices (e.g. `'users.0.name'`). Return `default` if any key/index is missing "
            "or a type mismatch occurs. Empty path returns `data`."
        ),
        "test_code": """
from solution import get_path

def test_get_path():
    d = {"users": [{"name": "Ada"}, {"name": "Bob"}], "meta": {"ok": True}}
    assert get_path(d, "users.0.name") == "Ada"
    assert get_path(d, "users.1.name") == "Bob"
    assert get_path(d, "users.5.name", "missing") == "missing"
    assert get_path(d, "meta.ok") is True
    assert get_path(d, "") == d
""",
    },
    {
        "id": "train_10_email_normalize",
        "tags": ["parsing", "validation"],
        "prompt": (
            "Write `normalize_email(email: str) -> str` that strips whitespace, lowercases the domain, "
            "and for `gmail.com` / `googlemail.com` removes dots in the local part and strips any `+tag` suffix "
            "(also canonicalizing `googlemail.com` to `gmail.com`). "
            "For other domains, preserve the local part dots/plus tags (only lowercase). "
            "Raise ValueError if there isn't exactly one `@` or either side is empty."
        ),
        "test_code": """
import pytest
from solution import normalize_email

def test_email():
    assert normalize_email("  J.Doe+news@GoogleMail.com ") == "jdoe@gmail.com"
    assert normalize_email("a.b+tag@company.org") == "a.b+tag@company.org"
    with pytest.raises(ValueError):
        normalize_email("no-at-sign.com")
    with pytest.raises(ValueError):
        normalize_email("@domain.com")
""",
    },
]

EXTRA_HOLDOUT_TASKS = [
    {
        "id": "holdout_06_url_query_merge",
        "tags": ["parsing", "validation"],
        "prompt": (
            "Write `merge_query_params(url: str, updates: dict[str, str | None]) -> str` that updates query "
            "parameters on a URL while preserving scheme, host, path, and fragment. "
            "If an update value is `None`, remove that key if present. "
            "Keep remaining parameters sorted alphabetically by key."
        ),
        "test_code": """
from solution import merge_query_params

def test_merge_query():
    assert merge_query_params("https://example.com/a?b=2&a=1#top", {"b": "20", "c": "3"}) == "https://example.com/a?a=1&b=20&c=3#top"
    assert merge_query_params("https://example.com/a?x=1&y=2", {"x": None}) == "https://example.com/a?y=2"
    assert merge_query_params("https://example.com/p", {"k": "hello world"}) == "https://example.com/p?k=hello+world"
""",
    },
    {
        "id": "holdout_07_csv_row_split",
        "tags": ["parsing", "validation"],
        "prompt": (
            "Write `split_csv_row(line: str) -> list[str]` that parses a single CSV row without using the `csv` module. "
            "Support double-quoted fields containing commas and escaped doubled quotes (`\"\"`). "
            "Raise ValueError on unclosed quotes."
        ),
        "test_code": """
import pytest
from solution import split_csv_row

def test_csv_row():
    assert split_csv_row('a,"b,c","d""e",') == ["a", "b,c", 'd"e', ""]
    assert split_csv_row("1,2,3") == ["1", "2", "3"]
    with pytest.raises(ValueError):
        split_csv_row('a,"unclosed')
""",
    },
    {
        "id": "holdout_08_circuit_breaker",
        "tags": ["stateful", "algorithms"],
        "prompt": (
            "Implement `CircuitBreaker(failure_threshold: int, recovery_timeout: float)`. "
            "Starts in `'closed'` state. `allow(now: float) -> bool`: returns True when `'closed'`; "
            "when `'open'`, returns False until `now - opened_at >= recovery_timeout`, at which point it transitions "
            "to `'half_open'` and returns True. "
            "`record_success()` sets state to `'closed'` and resets failure count. "
            "`record_failure(now: float)` increments failures; if in `'half_open'` or failures >= threshold, "
            "transitions to `'open'` with `opened_at = now`."
        ),
        "test_code": """
from solution import CircuitBreaker

def test_breaker():
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout=10.0)
    assert cb.allow(0) is True
    cb.record_failure(1)
    assert cb.state == "closed"
    cb.record_failure(2)
    assert cb.state == "open"
    assert cb.allow(5) is False
    assert cb.allow(12) is True
    assert cb.state == "half_open"
    cb.record_failure(12)
    assert cb.state == "open"
    assert cb.allow(22) is True
    cb.record_success()
    assert cb.state == "closed"
""",
    },
    {
        "id": "holdout_09_log_line_parser",
        "tags": ["parsing", "validation"],
        "prompt": (
            "Write `parse_log_line(line: str) -> dict` for lines formatted as "
            "`YYYY-MM-DD HH:MM:SS [LEVEL] service: message`. "
            "Valid levels are `DEBUG`, `INFO`, `WARN`, `ERROR`. "
            "Return `{'timestamp': ..., 'level': ..., 'service': ..., 'message': ...}` with trimmed message. "
            "Raise ValueError if format or level is invalid."
        ),
        "test_code": """
import pytest
from solution import parse_log_line

def test_log_line():
    res = parse_log_line("2026-12-23 11:15:00 [ERROR] auth-svc: invalid token  ")
    assert res == {
        "timestamp": "2026-12-23 11:15:00",
        "level": "ERROR",
        "service": "auth-svc",
        "message": "invalid token",
    }
    with pytest.raises(ValueError):
        parse_log_line("2026-12-23 11:15:00 [FATAL] auth-svc: boom")
    with pytest.raises(ValueError):
        parse_log_line("not a log line")
""",
    },
    {
        "id": "holdout_10_lru_ttl_evictor",
        "tags": ["stateful", "algorithms"],
        "prompt": (
            "Implement `BoundedTTLCache(capacity: int, ttl_seconds: float)` with `set(key, value, now)` "
            "and `get(key, now, default=None)`. Expired entries (`now - created_at >= ttl_seconds`) are treated "
            "as missing and evicted. When inserting a new key at capacity (after purging expired entries), "
            "evict the least-recently-used key. Calling `get` on a live key refreshes its recency (but not its TTL)."
        ),
        "test_code": """
from solution import BoundedTTLCache

def test_bounded_ttl():
    c = BoundedTTLCache(capacity=2, ttl_seconds=10.0)
    c.set("a", 1, now=0)
    c.set("b", 2, now=1)
    assert c.get("a", now=2) == 1  # refreshes a
    c.set("c", 3, now=3)           # evicts b (LRU)
    assert c.get("b", now=4) is None
    assert c.get("a", now=9) == 1
    assert c.get("a", now=10) is None  # TTL expired at 0+10
""",
    },
]

TRAIN_TASKS.extend(EXTRA_TRAIN_TASKS)
HOLDOUT_TASKS.extend(EXTRA_HOLDOUT_TASKS)

CUSTOM_PROJECT_TASKS = [
    {
        "id": "custom_01_solastreet_address_norm",
        "tags": ["parsing", "validation"],
        "prompt": (
            "Write `normalize_address(raw: str) -> str` that canonicalizes a street address for deduplication: "
            "strip leading/trailing whitespace, lowercase, remove commas and periods, collapse multiple spaces to one, "
            "and expand standalone abbreviations: `st`->`street`, `rd`->`road`, `ave`->`avenue`, `blvd`->`boulevard`. "
            "Raise ValueError if the normalized result is empty."
        ),
        "test_code": """
import pytest
from solution import normalize_address

def test_normalize_address():
    assert normalize_address("  15  Arbuthnot Rd., Central, HK ") == "15 arbuthnot road central hk"
    assert normalize_address("239 Sime Rd.") == "239 sime road"
    assert normalize_address("100 Main St. Ave.") == "100 main street avenue"
    with pytest.raises(ValueError):
        normalize_address("   , .  ")
""",
    },
    {
        "id": "custom_02_backit_fee_split",
        "tags": ["algorithms", "validation"],
        "prompt": (
            "Write `compute_launch_allocation(total_supply: int, treasury_pct: float = 5.0) -> dict` "
            "returning `{'treasury': int, 'creator': int}` where `treasury` is `floor(total_supply * treasury_pct / 100)` "
            "using exact integer/Decimal arithmetic (no float drift), and `creator` is `total_supply - treasury`. "
            "Raise ValueError if `total_supply <= 0` or `treasury_pct < 0` or `treasury_pct >= 100`."
        ),
        "test_code": """
import pytest
from solution import compute_launch_allocation

def test_allocation():
    assert compute_launch_allocation(1_000_000) == {"treasury": 50_000, "creator": 950_000}
    assert compute_launch_allocation(1001, 5.0) == {"treasury": 50, "creator": 951}
    with pytest.raises(ValueError):
        compute_launch_allocation(0)
    with pytest.raises(ValueError):
        compute_launch_allocation(1000, 100.0)
""",
    },
    {
        "id": "custom_03_wavy_rmssd",
        "tags": ["algorithms", "validation"],
        "prompt": (
            "Write `compute_rmssd(rr_intervals_ms: list[float]) -> float` that computes the RMSSD "
            "(root mean square of successive differences) rounded to 2 decimal places. "
            "Raise ValueError if fewer than 2 intervals are given or any interval is <= 0."
        ),
        "test_code": """
import pytest
from solution import compute_rmssd

def test_rmssd():
    assert compute_rmssd([800, 810, 790, 800]) == 14.14
    assert compute_rmssd([750, 750, 750]) == 0.0
    with pytest.raises(ValueError):
        compute_rmssd([800])
    with pytest.raises(ValueError):
        compute_rmssd([800, -10, 790])
""",
    },
]
