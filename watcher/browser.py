import random
from playwright.sync_api import sync_playwright


# --- Launch args (matching browser/stealth.rs) ---
LAUNCH_ARGS = [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-infobars",
    "--disable-dev-shm-usage",
    "--disable-blink-features=AutomationControlled",
    "--disable-features=IsolateOrigins,site-per-process",
    "--disable-web-security",
    "--ignore-certificate-errors",
    "--allow-running-insecure-content",
    "--disable-extensions",
    "--disable-plugins-discovery",
    "--disable-accelerated-2d-canvas",
    "--disable-gpu",
    "--window-size=1920,1080",
    "--start-maximized",
]

# These default args must NOT be added by the browser
IGNORE_DEFAULT_ARGS = [
    "--enable-automation",
    "--enable-blink-features=AutomationControlled",
]

# --- User agent rotation ---
USER_AGENTS = [
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
]

# --- Stealth JS (matching browser/stealth.rs) ---
STEALTH_SCRIPT = """
// 1. navigator.webdriver → false
Object.defineProperty(Navigator.prototype, 'webdriver', {
    get: () => false,
    configurable: true,
});

// 2. Fake plugin array (Chrome PDF Plugin, Chrome PDF Viewer, Native Client)
Object.defineProperty(Navigator.prototype, 'plugins', {
    get: () => {
        const makePlugin = (name, description, filename) => {
            const p = Object.create(Plugin.prototype);
            Object.defineProperties(p, {
                name: { value: name },
                description: { value: description },
                filename: { value: filename },
                length: { value: 1 },
            });
            return p;
        };
        const plugins = [
            makePlugin('Chrome PDF Plugin', 'Portable Document Format', 'internal-pdf-viewer'),
            makePlugin('Chrome PDF Viewer', '', 'mhjfbmdgcfjbbpaeojofohoefgiehjai'),
            makePlugin('Native Client', '', 'internal-nacl-plugin'),
        ];
        const arr = Object.create(PluginArray.prototype);
        plugins.forEach((p, i) => { arr[i] = p; });
        Object.defineProperty(arr, 'length', { value: plugins.length });
        arr.item = (i) => plugins[i] || null;
        arr.namedItem = (name) => plugins.find(p => p.name === name) || null;
        return arr;
    },
});

// 3. Navigator properties
Object.defineProperty(Navigator.prototype, 'languages', {
    get: () => ['en-US', 'en'],
});
Object.defineProperty(Navigator.prototype, 'platform', {
    get: () => 'Linux x86_64',
});
Object.defineProperty(Navigator.prototype, 'hardwareConcurrency', {
    get: () => 8,
});
Object.defineProperty(Navigator.prototype, 'deviceMemory', {
    get: () => 8,
});
Object.defineProperty(Navigator.prototype, 'connection', {
    get: () => ({
        effectiveType: '4g',
        rtt: 50,
        downlink: 10,
        saveData: false,
    }),
});

// 4. Permissions API override
const originalQuery = window.navigator.permissions.query;
window.navigator.permissions.query = (params) => {
    if (params.name === 'notifications') {
        return Promise.resolve({ state: Notification.permission });
    }
    return originalQuery.call(window.navigator.permissions, params);
};

// 5. Chrome runtime object
window.chrome = {
    runtime: {},
    loadTimes: () => {},
    csi: () => {},
    app: {},
};

// 6. Function.prototype.toString masking
const origToString = Function.prototype.toString;
Function.prototype.toString = function() {
    if (this === window.navigator.permissions.query) {
        return 'function query() { [native code] }';
    }
    return origToString.call(this);
};
"""

# --- Default headers (matching browser/stealth.rs) ---
DEFAULT_HEADERS = {
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Sec-Ch-Ua": '"Chromium";v="131", "Not A(Brand";v="24"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Linux"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
}


def fetch(url: str, proxy: str | None = None, timeout: int = 30, wait: int = 5) -> dict:
    """Fetch a URL using a stealth headless browser. Returns status, headers, body, final URL."""
    with sync_playwright() as p:
        proxy_cfg = {"server": proxy} if proxy else None
        ua = random.choice(USER_AGENTS)

        browser = p.chromium.launch(
            headless=True,
            args=LAUNCH_ARGS,
            ignore_default_args=IGNORE_DEFAULT_ARGS,
            proxy=proxy_cfg,
        )

        context = browser.new_context(
            ignore_https_errors=True,
            user_agent=ua,
            viewport={"width": 1920, "height": 1080},
            locale="en-US",
            timezone_id="America/New_York",
            extra_http_headers=DEFAULT_HEADERS,
        )

        # Inject stealth script before any page JS runs
        context.add_init_script(STEALTH_SCRIPT)

        page = context.new_page()

        # Track the last main-frame response (captures post-challenge reload)
        final = {}

        def on_response(response):
            if response.frame == page.main_frame:
                try:
                    final["status"] = response.status
                    final["headers"] = dict(response.headers)
                except Exception:
                    pass

        page.on("response", on_response)

        resp = page.goto(url, timeout=timeout * 1000, wait_until="domcontentloaded")

        # Wait for JS challenges to resolve and page to reload
        try:
            page.wait_for_load_state("networkidle", timeout=timeout * 1000)
        except Exception:
            pass

        result = {
            "status": final.get("status", resp.status if resp else 0),
            "url": page.url,
            "headers": final.get("headers", dict(resp.headers) if resp else {}),
            "body": page.content(),
        }

        browser.close()
        return result
