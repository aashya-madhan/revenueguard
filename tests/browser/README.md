# Browser regression tests

Run only with a disposable local PostgreSQL instance. The server refuses non-loopback database targets and populated databases. It requires a freshly created database with an rg_browser_ prefix. The smoke test requires the server's test marker and an explicit loopback URL.

1. From the repository root, install the application requirements in an isolated Python environment.
2. From `tests/browser/`, run `npm ci` and `npx playwright-core install chromium`, or set REVENUEGUARD_BROWSER_EXECUTABLE to a local Chromium-family browser executable.
3. Create an empty rg_browser_ test database on the isolated PostgreSQL instance. Set REVENUEGUARD_TEST_DSN to its loopback DSN with an explicit port, REVENUEGUARD_TEST_ISOLATED to 1, and PORT to a free local HTTP port.
4. From the root, run python -B -m tests.browser.server. In a second shell, set REVENUEGUARD_TEST_ISOLATED to 1 and REVENUEGUARD_BROWSER_URL to the explicit http://127.0.0.1:<PORT> URL. From `tests/browser/`, run `npm test`.
5. Stop the server when finished. Use a fresh disposable database for every run. The script puts three synthetic screenshots in tests/browser/artifacts/, which Git ignores.

The test exercises both the normal Chart.js CDN request and its blocked-resource fallback. It creates only synthetic accounts and records on the dedicated test server.
