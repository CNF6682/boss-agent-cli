from boss_agent_cli.auth.browser import login_via_browser, refresh_stoken


class _FakePage:
	def __init__(self, *, stoken: str = "") -> None:
		self._stoken = stoken
		self.handlers = {}

	def goto(self, url, wait_until=None, timeout=None):
		return None

	def on(self, event, handler):
		self.handlers[event] = handler

	def wait_for_load_state(self, state, timeout=None):
		if state == "networkidle":
			raise TimeoutError("Timeout 30000ms exceeded.")
		return None

	def evaluate(self, script):
		if script == "navigator.userAgent":
			return "fake-user-agent"
		if "__zp_stoken__" in script:
			return self._stoken
		return ""


class _FakeContext:
	def __init__(self, cookies):
		self._cookies = cookies
		self._page = _FakePage()

	def new_page(self):
		return self._page

	def cookies(self):
		return self._cookies

	def add_cookies(self, cookies):
		self._cookies.extend([
			{
				"name": item["name"],
				"value": item["value"],
				"domain": item.get("domain", ".zhipin.com"),
			}
			for item in cookies
		])


class _FakeBrowser:
	def __init__(self, context):
		self._context = context
		self.closed = False

	def new_context(self, **kwargs):
		return self._context

	def close(self):
		self.closed = True


class _FakePlaywright:
	def __init__(self, browser):
		self.chromium = self
		self._browser = browser

	def launch(self, headless=False):
		return self._browser


class _FakeSyncPlaywright:
	def __init__(self, playwright):
		self._playwright = playwright

	def __enter__(self):
		return self._playwright

	def __exit__(self, exc_type, exc, tb):
		return False


def test_login_via_browser_tolerates_networkidle_timeout(monkeypatch):
	context = _FakeContext([
		{"name": "wt2", "value": "cookie-wt2", "domain": ".zhipin.com"},
		{"name": "__zp_stoken__", "value": "cookie-stoken", "domain": ".zhipin.com"},
	])
	browser = _FakeBrowser(context)
	playwright = _FakePlaywright(browser)

	monkeypatch.setattr(
		"boss_agent_cli.auth.browser.sync_playwright",
		lambda: _FakeSyncPlaywright(playwright),
	)
	monkeypatch.setattr("boss_agent_cli.auth.browser.time.sleep", lambda *_args, **_kwargs: None)

	result = login_via_browser(timeout=1)

	assert result["cookies"]["wt2"] == "cookie-wt2"
	assert result["stoken"] == "cookie-stoken"
	assert result["user_agent"] == "fake-user-agent"
	assert browser.closed is True


def test_refresh_stoken_tolerates_networkidle_timeout(monkeypatch):
	context = _FakeContext([
		{"name": "__zp_stoken__", "value": "fresh-stoken", "domain": ".zhipin.com"},
	])
	browser = _FakeBrowser(context)
	playwright = _FakePlaywright(browser)

	monkeypatch.setattr(
		"boss_agent_cli.auth.browser.sync_playwright",
		lambda: _FakeSyncPlaywright(playwright),
	)

	result = refresh_stoken({"wt2": "cookie-wt2"}, "fake-user-agent")

	assert result == "fresh-stoken"
	assert browser.closed is True
