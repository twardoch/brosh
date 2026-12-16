"""Tests for brosh.browser module."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from playwright.async_api import Error as PlaywrightError

from brosh.browser import BrowserManager


class TestBrowserManager:
    """Test the BrowserManager class."""

    def test_browser_manager_initialization(self) -> None:
        """Test BrowserManager initialization."""
        manager = BrowserManager()

        assert hasattr(manager, "debug_ports")
        assert isinstance(manager.debug_ports, dict)
        assert "chrome" in manager.debug_ports
        assert "edge" in manager.debug_ports
        assert "safari" in manager.debug_ports

    def test_get_browser_name_empty_string(self) -> None:
        """Test get_browser_name with empty app string."""
        manager = BrowserManager()

        with patch("platform.system") as mock_system:
            # Test macOS
            mock_system.return_value = "Darwin"
            assert manager.get_browser_name("") == "chrome"

            # Test Windows
            mock_system.return_value = "Windows"
            assert manager.get_browser_name("") == "chrome"

            # Test Linux
            mock_system.return_value = "Linux"
            assert manager.get_browser_name("") == "chrome"

    def test_get_browser_name_specific_browser(self) -> None:
        """Test get_browser_name with specific browser names."""
        manager = BrowserManager()

        assert manager.get_browser_name("chrome") == "chrome"
        assert manager.get_browser_name("edge") == "edge"
        assert manager.get_browser_name("safari") == "safari"

    def test_get_browser_name_invalid_browser(self) -> None:
        """Test get_browser_name with invalid browser name."""
        manager = BrowserManager()

        # The method doesn't raise ValueError, it returns fallback browser
        result = manager.get_browser_name("invalid_browser")
        assert result == "chrome"  # Fallback browser

    def test_browser_path_detection(self) -> None:  # Removed unused mock_subprocess
        """Test browser path detection."""
        manager = BrowserManager()

        # Test that browser detection methods exist
        assert hasattr(manager, "is_browser_available")
        assert hasattr(manager, "find_browser_path")
        assert hasattr(manager, "get_browser_paths")

        # Test browser availability check
        with patch("os.path.exists", return_value=True):
            assert manager.is_browser_available("chrome") in [True, False]

    def test_find_browser_path(self) -> None:
        """Test finding browser executable path."""
        manager = BrowserManager()

        # This should return a path or None
        path = manager.find_browser_path("chrome")
        assert path is None or isinstance(path, str)

    def test_get_browser_paths(self) -> None:
        """Test getting possible browser paths."""
        manager = BrowserManager()

        paths = manager.get_browser_paths("chrome")
        assert isinstance(paths, list)

    @pytest.mark.asyncio
    async def test_launch_browser_and_connect(self) -> None:
        """Test launching browser and connecting."""
        manager = BrowserManager()

        # Mock subprocess for browser launch
        with patch("subprocess.Popen") as mock_popen:
            mock_process = MagicMock()
            mock_process.poll.return_value = None  # Still running
            mock_popen.return_value = mock_process

            # This method should exist
            assert hasattr(manager, "launch_browser_and_connect")

    def test_browser_failure_handling(self) -> None:
        """Test browser failure handling."""
        manager = BrowserManager()

        # Test with invalid browser path
        path = manager.find_browser_path("nonexistent_browser")
        assert path is None

    def test_get_screen_dimensions_default(self) -> None:
        """Test getting screen dimensions with defaults."""
        manager = BrowserManager()

        width, height = manager.get_screen_dimensions()

        # Should return reasonable default values
        assert width > 0
        assert height > 0
        assert isinstance(width, int)
        assert isinstance(height, int)

    @patch("tkinter.Tk")
    def test_get_screen_dimensions_tkinter(self, mock_tk: MagicMock) -> None:
        """Test getting screen dimensions using tkinter."""
        # Mock tkinter window
        mock_root = MagicMock()
        mock_root.winfo_screenwidth.return_value = 1920
        mock_root.winfo_screenheight.return_value = 1080
        mock_tk.return_value = mock_root

        manager = BrowserManager()
        with patch("platform.system", return_value="Windows"):
            width, height = manager.get_screen_dimensions()

        assert width == 1920
        assert height == 1080
        mock_root.destroy.assert_called_once()

    @patch("tkinter.Tk")
    def test_get_screen_dimensions_tkinter_failure(self, mock_tk: MagicMock) -> None:
        """Test screen dimensions fallback when tkinter fails."""
        mock_tk.side_effect = ImportError("No display")

        manager = BrowserManager()
        with patch("platform.system", return_value="Windows"):
            width, height = manager.get_screen_dimensions()

        # Should fall back to defaults
        assert width == 1440
        assert height == 900

    @pytest.mark.asyncio
    async def test_get_browser_instance_chrome(self) -> None:
        """Test getting browser instance for Chrome."""
        manager = BrowserManager()

        # Mock playwright
        mock_playwright = AsyncMock()
        mock_browser = AsyncMock()
        mock_context = AsyncMock()
        mock_page = AsyncMock()

        mock_playwright.chromium.connect_over_cdp = AsyncMock(return_value=mock_browser)
        mock_browser.new_context.return_value = mock_context
        mock_context.new_page.return_value = mock_page

        browser, context, page = await manager.get_browser_instance(mock_playwright, "chrome", 1024, 768, 100)

        assert browser == mock_browser
        assert context == mock_context
        assert page == mock_page

        mock_playwright.chromium.connect_over_cdp.assert_called_once()
        mock_browser.new_context.assert_called_once()
        mock_context.new_page.assert_called_once()

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "endpoint",
        [
            "http://127.0.0.1:9222",
            "ws://[::1]:9222/devtools/browser/id",
            "https://chrome.example.test/discovery?ticket=synthetic",
            "wss://chrome.example.test/lease/demo?ticket=synthetic",
        ],
    )
    async def test_explicit_browser_endpoint_is_passed_unchanged(
        self, endpoint: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Capture isolates its context and preserves the browser endpoint and defaults."""
        monkeypatch.setenv("BROSH_CDP_URL", endpoint)
        manager = BrowserManager()
        playwright = AsyncMock()
        browser, context, page = await manager.get_browser_instance(playwright, "chrome", 640, 480, 100)
        playwright.chromium.connect_over_cdp.assert_awaited_once_with(endpoint, timeout=30_000, no_defaults=True)
        browser.new_context.assert_awaited_once_with(viewport={"width": 640, "height": 480})
        context.new_page.assert_awaited_once_with()
        assert page is context.new_page.return_value

    @pytest.mark.asyncio
    async def test_explicit_browser_failure_does_not_launch_local_chrome(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A rejected connection fails without falling back or exposing credentials."""
        endpoint = "wss://chrome.example.test/lease/demo?ticket=synthetic"
        monkeypatch.setenv("BROSH_CDP_URL", endpoint)
        manager = BrowserManager()
        playwright = AsyncMock()
        playwright.chromium.connect_over_cdp.side_effect = PlaywrightError(endpoint)
        manager.launch_browser_and_connect = AsyncMock()
        with pytest.raises(RuntimeError, match="BROSH_CDP_URL") as error:
            await manager.get_browser_instance(playwright, "chrome", 640, 480, 100)
        assert "synthetic" not in str(error.value)
        manager.launch_browser_and_connect.assert_not_called()

    @pytest.mark.asyncio
    @pytest.mark.parametrize("endpoint", ["http://chrome.example.test:9222", "ws://192.0.2.1/devtools/browser/id"])
    async def test_explicit_plaintext_remote_endpoint_is_rejected(
        self, endpoint: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Plaintext is only available for loopback debugging endpoints."""
        monkeypatch.setenv("BROSH_CDP_URL", endpoint)
        playwright = AsyncMock()
        with pytest.raises(ValueError, match="HTTPS or WSS for non-loopback"):
            await BrowserManager().get_browser_instance(playwright, "chrome", 640, 480, 100)
        playwright.chromium.connect_over_cdp.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_explicit_endpoint_requires_no_defaults_support(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Older Playwright installations can still use local auto-detection."""
        monkeypatch.setenv("BROSH_CDP_URL", "wss://chrome.example.test/lease/demo")
        playwright = AsyncMock()
        with patch("brosh.browser.signature") as mock_signature:
            mock_signature.return_value.parameters = {"endpoint_url": None}
            with pytest.raises(RuntimeError, match=r"Playwright 1\.60 or newer"):
                await BrowserManager().get_browser_instance(playwright, "chrome", 640, 480, 100)
        playwright.chromium.connect_over_cdp.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_get_browser_instance_firefox(self) -> None:
        """Test getting browser instance for Firefox."""
        manager = BrowserManager()

        # Mock playwright
        mock_playwright = AsyncMock()
        mock_browser = AsyncMock()
        mock_context = AsyncMock()
        mock_page = AsyncMock()

        mock_playwright.firefox.launch.return_value = mock_browser
        mock_browser.new_context.return_value = mock_context
        mock_context.new_page.return_value = mock_page

        with pytest.raises(RuntimeError, match="Could not connect to or launch firefox browser"):
            await manager.get_browser_instance(mock_playwright, "firefox", 1920, 1080, 125)

    @pytest.mark.asyncio
    async def test_get_browser_instance_safari(self) -> None:
        """Test getting browser instance for Safari."""
        manager = BrowserManager()

        # Mock playwright
        mock_playwright = AsyncMock()
        mock_browser = AsyncMock()
        mock_context = AsyncMock()
        mock_page = AsyncMock()

        mock_playwright.webkit.launch.return_value = mock_browser
        mock_browser.new_context.return_value = mock_context
        mock_context.new_page.return_value = mock_page

        browser, context, page = await manager.get_browser_instance(mock_playwright, "safari", 1024, 768, 100)

        assert browser == mock_browser
        mock_playwright.webkit.launch.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_browser_instance_unsupported(self) -> None:
        """Test getting browser instance for unsupported browser."""
        manager = BrowserManager()
        mock_playwright = AsyncMock()

        with pytest.raises(RuntimeError, match="Could not connect to or launch unsupported browser"):
            await manager.get_browser_instance(mock_playwright, "unsupported", 1024, 768, 100)

    def test_debug_ports_configuration(self) -> None:
        """Test that debug ports are properly configured."""
        manager = BrowserManager()

        # Check that all expected browsers have debug ports
        expected_browsers = ["chrome", "edge", "safari"]
        for browser in expected_browsers:
            assert browser in manager.debug_ports
            assert isinstance(manager.debug_ports[browser], int)
            assert manager.debug_ports[browser] > 0

    @patch("platform.system")
    def test_platform_specific_browser_commands(self, mock_system: MagicMock) -> None:
        """Test platform-specific browser command generation."""
        manager = BrowserManager()

        # Test macOS
        mock_system.return_value = "Darwin"
        chrome_name = manager.get_browser_name("")
        assert chrome_name in ["chrome", "edge", "safari"]

        # Test Windows
        mock_system.return_value = "Windows"
        chrome_name = manager.get_browser_name("")
        assert chrome_name in ["chrome", "edge"]

        # Test Linux
        mock_system.return_value = "Linux"
        chrome_name = manager.get_browser_name("")
        assert chrome_name == "chrome"

    @pytest.mark.asyncio
    async def test_browser_context_configuration(self) -> None:
        """Test browser context configuration with custom settings."""
        manager = BrowserManager()

        # Mock playwright and browser
        mock_playwright = AsyncMock()
        mock_browser = AsyncMock()
        mock_context = AsyncMock()
        mock_page = AsyncMock()

        mock_playwright.chromium.connect_over_cdp.return_value = mock_browser
        mock_browser.new_context.return_value = mock_context
        mock_context.new_page.return_value = mock_page

        # Test with zoom level
        await manager.get_browser_instance(mock_playwright, "chrome", 1024, 768, 150)

        # Check that context was created with proper settings
        mock_browser.new_context.assert_called_once()


class TestBrowserManagerEdgeCases:
    """Test edge cases and error conditions for BrowserManager."""

    def test_browser_manager_with_invalid_dimensions(self) -> None:
        """Test browser manager with invalid screen dimensions."""
        manager = BrowserManager()

        # Dimensions should be positive integers
        width, height = manager.get_screen_dimensions()
        assert width > 0
        assert height > 0

    @patch("brosh.browser.subprocess.run")
    def test_launch_browser_with_different_platforms(self, mock_subprocess: MagicMock) -> None:
        """Test launching browsers on different platforms."""
        manager = BrowserManager()
        mock_subprocess.return_value = MagicMock(returncode=0)

        platforms = ["Darwin", "Windows", "Linux"]
        browsers = ["chrome", "edge", "safari"]

        for platform in platforms:
            with patch("platform.system", return_value=platform):
                for browser in browsers:
                    # Test that browser methods work
                    available = manager.is_browser_available(browser)
                    assert isinstance(available, bool)

                    path = manager.find_browser_path(browser)
                    assert path is None or isinstance(path, str)

    def test_browser_manager_singleton_behavior(self) -> None:
        """Test that BrowserManager can be instantiated multiple times."""
        manager1 = BrowserManager()
        manager2 = BrowserManager()

        # They should be separate instances but with same configuration
        assert id(manager1) != id(manager2)
        assert manager1.debug_ports == manager2.debug_ports
