"""
Apex Browser
------------
A simple Android browser app built with Kivy.

Screens:
  - Home     : search/URL bar + in-app WebView, decorative START/OFF toggle
  - Downloads: lists files downloaded through the in-app browser
  - Proxy    : add/save SOCKS5 or HTTP proxy profiles, test + apply them
  - Profile  : basic app info and a couple of simple settings

Assets expected (place next to this file, in an "assets" folder):
  - assets/home_bg.jpg   -> the wallpaper shown behind the home screen
  - assets/logo.png      -> the app logo (shown full-size, not cropped)

Notes on the proxy feature:
  Applying a proxy to Python's own requests (os.environ / System properties)
  does NOT automatically route the in-app WebView's traffic. To also proxy
  the WebView on Android you need the androidx.webkit library and its
  ProxyController API. This file calls it if available (see
  _apply_webview_proxy) and simply skips it, with a status message, if not.
  To enable it with buildozer, add to buildozer.spec:
      android.gradle_dependencies = androidx.webkit:webkit:1.8.0
"""

import datetime
import json
import os
from urllib.parse import quote

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import platform

if platform != "android":
    try:
        Window.size = (412, 860)
    except Exception:
        pass

# ----------------------------------------------------------------------
# Colors
# ----------------------------------------------------------------------
BG_DARK = (0.04, 0.02, 0.08, 1)
CARD_DARK = (0.09, 0.05, 0.16, 0.92)
CARD_BORDER = (0.62, 0.25, 1.0, 0.92)
PURPLE_GLOW = (0.58, 0.16, 0.98, 1)
PURPLE_DIM = (0.18, 0.08, 0.30, 0.88)
GREEN_ACTIVE = (0.12, 0.72, 0.32, 1)
RED_OFF = (0.78, 0.16, 0.24, 1)
TEXT_LIGHT = (0.96, 0.94, 1.0, 1)
TEXT_MUTED = (0.76, 0.70, 0.90, 1)
NAV_BG = (0.07, 0.04, 0.13, 0.98)

DEFAULT_HOME_URL = "https://www.google.com"
APP_VERSION = "1.1.0"

# Search engines the Profile screen lets you pick between.
SEARCH_ENGINES = {
    "Google": "https://www.google.com/search?q={}",
    "Bing": "https://www.bing.com/search?q={}",
    "DuckDuckGo": "https://duckduckgo.com/?q={}",
}

# A small, well-known list of ad/tracker domains. This is a plain privacy
# feature (like a lot of mainstream browsers ship): when "Ad block" is ON in
# Profile, requests to these domains are simply not loaded. It has nothing to
# do with bypassing anything on a site you're using normally.
AD_BLOCK_DOMAINS = (
    "doubleclick.net", "googlesyndication.com", "googleadservices.com",
    "adservice.google.com", "ads.yahoo.com", "adnxs.com", "taboola.com",
    "outbrain.com", "scorecardresearch.com", "popads.net", "propellerads.com",
)

DEFAULT_SETTINGS = {
    "search_engine": "Google",
    "adblock": True,
    "dark_pages": False,
    "wallpaper_on": True,
}


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def _asset_path(filename):
    app = App.get_running_app()
    base = app.user_data_dir if (app and getattr(app, "user_data_dir", None)) else ""
    candidates = [
        os.path.join(os.getcwd(), "assets", filename),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", filename),
    ]
    if base:
        candidates.append(os.path.join(base, "assets", filename))
    for p in candidates:
        if p and os.path.exists(p):
            return p
    return candidates[0]


def _downloads_dir():
    app = App.get_running_app()
    base = app.user_data_dir if (app and getattr(app, "user_data_dir", None)) else os.getcwd()
    path = os.path.join(base, "downloads")
    os.makedirs(path, exist_ok=True)
    return path


def _data_file(filename):
    app = App.get_running_app()
    base = app.user_data_dir if (app and getattr(app, "user_data_dir", None)) else os.getcwd()
    return os.path.join(base, filename)


def _load_json(filename, default):
    path = _data_file(filename)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(filename, data):
    path = _data_file(filename)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return True
    except Exception:
        return False


def load_settings():
    data = _load_json("settings.json", dict(DEFAULT_SETTINGS))
    merged = dict(DEFAULT_SETTINGS)
    merged.update(data or {})
    return merged


def save_settings(settings):
    _save_json("settings.json", settings)


def load_bookmarks():
    return _load_json("bookmarks.json", [])


def save_bookmarks(items):
    _save_json("bookmarks.json", items)


def load_history():
    return _load_json("history.json", [])


def add_history_entry(url, title=""):
    items = load_history()
    items = [h for h in items if h.get("url") != url]
    items.insert(0, {
        "url": url,
        "title": title or url,
        "time": datetime.datetime.now().strftime("%d %b, %H:%M"),
    })
    items = items[:200]
    _save_json("history.json", items)
    return items


def clear_history():
    _save_json("history.json", [])


def _human_size(num_bytes):
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return "{:.1f} {}".format(size, unit) if unit != "B" else "{} B".format(int(size))
        size /= 1024
    return "{:.1f} GB".format(size)


# ----------------------------------------------------------------------
# Reusable widgets
# ----------------------------------------------------------------------
class NeonCard(BoxLayout):
    def __init__(self, fill_rgba=CARD_DARK, border_rgba=CARD_BORDER, radius=dp(18), **kwargs):
        super().__init__(**kwargs)
        self._fill_rgba = fill_rgba
        self._border_rgba = border_rgba
        self._radius = radius
        with self.canvas.before:
            self._fill_col = Color(*self._fill_rgba)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])
            self._line_col = Color(*self._border_rgba)
            self._line = Line(
                rounded_rectangle=(self.x, self.y, self.width, self.height, self._radius),
                width=dp(1.4),
            )
        self.bind(pos=self._update_canvas, size=self._update_canvas)

    def _update_canvas(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._line.rounded_rectangle = (self.x, self.y, self.width, self.height, self._radius)


class NeonButton(ButtonBehavior, Label):
    def __init__(self, active=False, bg_rgba=None, accent_rgba=PURPLE_GLOW, dim_rgba=PURPLE_DIM,
                 radius=dp(16), **kwargs):
        kwargs.setdefault("color", TEXT_LIGHT)
        kwargs.setdefault("bold", True)
        super().__init__(**kwargs)
        self._active = active
        self._custom_bg = bg_rgba
        self._accent = accent_rgba
        self._dim = dim_rgba
        self._radius = radius
        initial_bg = self._custom_bg if self._custom_bg is not None else (
            self._accent if self._active else self._dim
        )
        with self.canvas.before:
            self._bg_col = Color(*initial_bg)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])
            self._bd_col = Color(*self._accent)
            self._bd = Line(
                rounded_rectangle=(self.x, self.y, self.width, self.height, self._radius),
                width=dp(1.3),
            )
        self.bind(pos=self._sync, size=self._sync)

    def set_active(self, active, custom_bg=None):
        self._active = active
        self._custom_bg = custom_bg
        if custom_bg is not None:
            self._bg_col.rgba = custom_bg
        elif self._active:
            self._bg_col.rgba = self._accent
        else:
            self._bg_col.rgba = self._dim

    def _sync(self, *_):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._bd.rounded_rectangle = (self.x, self.y, self.width, self.height, self._radius)


def labeled_input(hint, default=""):
    return TextInput(
        text=default,
        hint_text=hint,
        multiline=False,
        size_hint_y=None,
        height=dp(40),
        background_color=(0.12, 0.06, 0.21, 1),
        foreground_color=TEXT_LIGHT,
        hint_text_color=TEXT_MUTED,
        cursor_color=PURPLE_GLOW,
        font_size=sp(13),
    )


# ----------------------------------------------------------------------
# Android WebView controller (in-app browser, download capture only)
# ----------------------------------------------------------------------
class AndroidWebViewController:
    """Wraps a native android.webkit.WebView mounted over the Kivy window.

    No form-filling / scripted input of any kind: this only loads pages,
    lets the user browse normally, and captures file downloads so they
    show up in the Downloads screen.
    """

    def __init__(self, on_visibility_change=None, on_download=None, on_page_loaded=None):
        self.webview = None
        self.top_bar = None
        self.url_label = None
        self.star_label = None
        self.visible = False
        self.available = False
        self.last_error = ""
        self.on_visibility_change = on_visibility_change
        self.on_download = on_download
        self.on_page_loaded = on_page_loaded  # callback(url, title)
        self._current_proxy = None

        settings = load_settings()
        self.adblock_enabled = bool(settings.get("adblock", True))
        self.dark_pages_enabled = bool(settings.get("dark_pages", False))

        if platform == "android":
            try:
                from jnius import autoclass, PythonJavaClass, java_method

                self._autoclass = autoclass
                self.PythonActivity = autoclass("org.kivy.android.PythonActivity")
                self.WebView = autoclass("android.webkit.WebView")
                self.WebViewClient = autoclass("android.webkit.WebViewClient")
                self.Intent = autoclass("android.content.Intent")
                self.Uri = autoclass("android.net.Uri")
                self.Color = autoclass("android.graphics.Color")
                self.Gravity = autoclass("android.view.Gravity")
                self.LinearLayout = autoclass("android.widget.LinearLayout")
                self.Button = autoclass("android.widget.Button")
                self.TextView = autoclass("android.widget.TextView")
                self.FrameLayoutParams = autoclass("android.widget.FrameLayout$LayoutParams")
                self.LinearLayoutParams = autoclass("android.widget.LinearLayout$LayoutParams")
                self.View = autoclass("android.view.View")
                self.DownloadManager = autoclass("android.app.DownloadManager")
                self.Environment = autoclass("android.os.Environment")

                class SafeWebViewClient(PythonJavaClass):
                    __javainterfaces__ = []
                    __javacontext__ = "app"

                    def __init__(self, activity, intent_cls, uri_cls, ctrl):
                        super().__init__()
                        self._activity = activity
                        self._Intent = intent_cls
                        self._Uri = uri_cls
                        self._ctrl = ctrl

                    @java_method("(Landroid/webkit/WebView;Ljava/lang/String;)V")
                    def onPageFinished(self, view, url):
                        if self._ctrl.url_label is not None and url:
                            self._ctrl.url_label.setText(url)
                        if url and callable(self._ctrl.on_page_loaded):
                            try:
                                title = view.getTitle() or url
                            except Exception:
                                title = url
                            Clock.schedule_once(
                                lambda *_: self._ctrl.on_page_loaded(url, title), 0)

                    @java_method("(Landroid/webkit/WebView;Ljava/lang/String;)Z")
                    def shouldOverrideUrlLoading(self, view, url):
                        if not url:
                            return False
                        if url.startswith(("http://", "https://")):
                            return False
                        try:
                            ext = self._Intent(self._Intent.ACTION_VIEW, self._Uri.parse(url))
                            self._activity.startActivity(ext)
                            return True
                        except Exception:
                            return True

                    @java_method(
                        "(Landroid/webkit/WebView;Landroid/webkit/WebResourceRequest;)"
                        "Landroid/webkit/WebResourceResponse;"
                    )
                    def shouldInterceptRequest(self, view, request):
                        # Simple privacy ad/tracker block -- only active when the
                        # person turns "Ad block" on in Profile. It never touches
                        # the normal page itself, only known ad-network domains.
                        if not self._ctrl.adblock_enabled:
                            return None
                        try:
                            url = request.getUrl().toString()
                        except Exception:
                            return None
                        if url and any(dom in url for dom in AD_BLOCK_DOMAINS):
                            try:
                                WebResourceResponse = self._ctrl._autoclass(
                                    "android.webkit.WebResourceResponse")
                                ByteArrayInputStream = self._ctrl._autoclass(
                                    "java.io.ByteArrayInputStream")
                                empty_stream = ByteArrayInputStream(bytes())
                                return WebResourceResponse("text/plain", "utf-8", empty_stream)
                            except Exception:
                                return None
                        return None

                class DownloadListener(PythonJavaClass):
                    __javainterfaces__ = ["android/webkit/DownloadListener"]
                    __javacontext__ = "app"

                    def __init__(self, ctrl):
                        super().__init__()
                        self._ctrl = ctrl

                    @java_method(
                        "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;"
                        "Ljava/lang/String;J)V"
                    )
                    def onDownloadStart(self, url, user_agent, content_disposition, mimetype, length):
                        self._ctrl._start_download(url, mimetype)

                class BackClickListener(PythonJavaClass):
                    __javainterfaces__ = ["android/view/View$OnClickListener"]
                    __javacontext__ = "app"

                    def __init__(self, ctrl):
                        super().__init__()
                        self._ctrl = ctrl

                    @java_method("(Landroid/view/View;)V")
                    def onClick(self, v):
                        self._ctrl.go_back_or_close()

                class CloseClickListener(PythonJavaClass):
                    __javainterfaces__ = ["android/view/View$OnClickListener"]
                    __javacontext__ = "app"

                    def __init__(self, ctrl):
                        super().__init__()
                        self._ctrl = ctrl

                    @java_method("(Landroid/view/View;)V")
                    def onClick(self, v):
                        self._ctrl.hide()

                self._SafeWebViewClient = SafeWebViewClient
                self._DownloadListener = DownloadListener
                self._BackClickListener = BackClickListener
                self._CloseClickListener = CloseClickListener
                self.available = True
            except Exception as exc:
                self.available = False
                self.last_error = str(exc)

    # -- visibility ------------------------------------------------
    def _set_visible_state(self, is_vis):
        self.visible = is_vis
        if callable(self.on_visibility_change):
            Clock.schedule_once(lambda *_: self.on_visibility_change(is_vis), 0)

    # -- mounting ----------------------------------------------------
    def ensure_mounted(self):
        if not self.available:
            return False
        if self.webview is not None:
            return True
        try:
            activity = self.PythonActivity.mActivity
            ctrl = self
            bar_h = int(dp(48))

            def _create():
                try:
                    bar = ctrl.LinearLayout(activity)
                    bar.setOrientation(ctrl.LinearLayout.HORIZONTAL)
                    bar.setGravity(ctrl.Gravity.CENTER_VERTICAL)
                    bar.setBackgroundColor(ctrl.Color.parseColor("#140826"))
                    bar.setPadding(int(dp(8)), int(dp(4)), int(dp(8)), int(dp(4)))

                    back_btn = ctrl.Button(activity)
                    back_btn.setText("< Back")
                    back_btn.setTextColor(ctrl.Color.WHITE)
                    back_btn.setBackgroundColor(ctrl.Color.parseColor("#6A24C8"))
                    back_btn.setOnClickListener(ctrl._BackClickListener(ctrl))

                    url_tv = ctrl.TextView(activity)
                    url_tv.setText(DEFAULT_HOME_URL)
                    url_tv.setTextColor(ctrl.Color.parseColor("#E5DCFF"))
                    url_tv.setSingleLine(True)
                    url_tv.setPadding(int(dp(10)), 0, int(dp(10)), 0)

                    close_btn = ctrl.Button(activity)
                    close_btn.setText("X")
                    close_btn.setTextColor(ctrl.Color.WHITE)
                    close_btn.setBackgroundColor(ctrl.Color.parseColor("#9E1B32"))
                    close_btn.setOnClickListener(ctrl._CloseClickListener(ctrl))

                    bar.addView(back_btn, ctrl.LinearLayoutParams(
                        ctrl.LinearLayoutParams.WRAP_CONTENT, ctrl.LinearLayoutParams.MATCH_PARENT))
                    bar.addView(url_tv, ctrl.LinearLayoutParams(
                        0, ctrl.LinearLayoutParams.MATCH_PARENT, 1.0))
                    bar.addView(close_btn, ctrl.LinearLayoutParams(
                        ctrl.LinearLayoutParams.WRAP_CONTENT, ctrl.LinearLayoutParams.MATCH_PARENT))

                    bar_params = ctrl.FrameLayoutParams(ctrl.FrameLayoutParams.MATCH_PARENT, bar_h)
                    bar_params.gravity = ctrl.Gravity.TOP

                    wv = ctrl.WebView(activity)
                    settings = wv.getSettings()
                    settings.setJavaScriptEnabled(True)
                    settings.setDomStorageEnabled(True)
                    settings.setDatabaseEnabled(True)
                    settings.setUseWideViewPort(True)
                    settings.setLoadWithOverviewMode(True)
                    if ctrl.dark_pages_enabled:
                        ctrl._set_force_dark(settings, True)
                    try:
                        wv.setWebViewClient(ctrl._SafeWebViewClient(activity, ctrl.Intent, ctrl.Uri, ctrl))
                    except Exception:
                        wv.setWebViewClient(ctrl.WebViewClient())
                    try:
                        wv.setDownloadListener(ctrl._DownloadListener(ctrl))
                    except Exception:
                        pass

                    wv_params = ctrl.FrameLayoutParams(
                        ctrl.FrameLayoutParams.MATCH_PARENT, ctrl.FrameLayoutParams.MATCH_PARENT)
                    wv_params.topMargin = bar_h

                    activity.addContentView(wv, wv_params)
                    activity.addContentView(bar, bar_params)

                    wv.setVisibility(ctrl.View.GONE)
                    bar.setVisibility(ctrl.View.GONE)

                    ctrl.webview = wv
                    ctrl.top_bar = bar
                    ctrl.url_label = url_tv
                except Exception as exc:
                    ctrl.last_error = str(exc)

            from android.runnable import run_on_ui_thread
            run_on_ui_thread(_create)()
            return self.webview is not None
        except Exception as exc:
            self.last_error = str(exc)
            return False

    # -- navigation ----------------------------------------------------
    def show_url(self, url):
        target = (url or "").strip()
        if not target:
            return False
        if not target.startswith(("http://", "https://")):
            target = "https://" + target
        if not self.ensure_mounted():
            return False
        try:
            from android.runnable import run_on_ui_thread
            ctrl = self

            def _load():
                if ctrl.webview is not None and ctrl.top_bar is not None:
                    ctrl.webview.setVisibility(ctrl.View.VISIBLE)
                    ctrl.top_bar.setVisibility(ctrl.View.VISIBLE)
                    if ctrl.url_label is not None:
                        ctrl.url_label.setText(target)
                    ctrl.webview.loadUrl(target)
                    ctrl._set_visible_state(True)

            run_on_ui_thread(_load)()
            return True
        except Exception as exc:
            self.last_error = str(exc)
            return False

    def go_back_or_close(self):
        if not self.available or self.webview is None or not self.visible:
            return False
        try:
            from android.runnable import run_on_ui_thread
            ctrl = self

            def _back():
                if ctrl.webview is not None and ctrl.webview.canGoBack():
                    ctrl.webview.goBack()
                else:
                    ctrl.hide()

            run_on_ui_thread(_back)()
            return True
        except Exception:
            return False

    def hide(self):
        if not self.available or self.webview is None:
            self._set_visible_state(False)
            return
        try:
            from android.runnable import run_on_ui_thread
            ctrl = self

            def _hide():
                if ctrl.webview is not None:
                    ctrl.webview.setVisibility(ctrl.View.GONE)
                if ctrl.top_bar is not None:
                    ctrl.top_bar.setVisibility(ctrl.View.GONE)
                ctrl._set_visible_state(False)

            run_on_ui_thread(_hide)()
        except Exception:
            pass

    # -- downloads ----------------------------------------------------
    def _start_download(self, url, mimetype):
        """Use Android's DownloadManager so the file lands in the app's
        downloads folder and shows up on the Downloads screen."""
        try:
            request = self.DownloadManager.Request(self.Uri.parse(url))
            request.setNotificationVisibility(
                self.DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
            filename = url.rsplit("/", 1)[-1] or "download"
            request.setDestinationInExternalFilesDir(
                self.PythonActivity.mActivity, None, filename)
            dm = self._autoclass("android.content.Context")
            manager = self.PythonActivity.mActivity.getSystemService("download")
            manager.enqueue(request)
            if callable(self.on_download):
                Clock.schedule_once(lambda *_: self.on_download(filename), 1.5)
        except Exception as exc:
            self.last_error = str(exc)

    # -- proxy ----------------------------------------------------
    def apply_proxy(self, host, port, proto="HTTP"):
        """Route the WebView's own traffic through the given proxy using
        androidx.webkit.ProxyController, if that library is present."""
        try:
            ProxyController = self._autoclass("androidx.webkit.ProxyController")
            ProxyConfigBuilder = self._autoclass("androidx.webkit.ProxyConfig$Builder")
            builder = ProxyConfigBuilder()
            rule = ("socks5://{}:{}" if proto == "SOCKS5" else "{}:{}").format(host, port)
            builder.addProxyRule(rule)
            config = builder.build()
            Executor = self._autoclass("java.util.concurrent.Executors")
            executor = Executor.newSingleThreadExecutor()
            Runnable = self._autoclass("java.lang.Runnable")
            ProxyController.getInstance().setProxyOverride(config, executor, Runnable())
            self._current_proxy = (host, port)
            return True, "WebView traffic now using {}:{}".format(host, port)
        except Exception as exc:
            return False, (
                "WebView proxy needs the androidx.webkit library "
                "(add it in buildozer.spec). Error: {}".format(exc)
            )

    # -- privacy / display toggles (Profile screen) ------------------
    def _set_force_dark(self, webview_settings, enabled):
        try:
            WebSettings = self._autoclass("android.webkit.WebSettings")
            mode = WebSettings.FORCE_DARK_ON if enabled else WebSettings.FORCE_DARK_OFF
            webview_settings.setForceDark(mode)
        except Exception as exc:
            # Older WebView versions (pre API 29) don't support force-dark;
            # safe to ignore, pages just stay in their normal colours.
            self.last_error = str(exc)

    def set_dark_pages(self, enabled):
        self.dark_pages_enabled = enabled
        if self.webview is None:
            return
        try:
            from android.runnable import run_on_ui_thread
            ctrl = self

            def _apply():
                ctrl._set_force_dark(ctrl.webview.getSettings(), enabled)

            run_on_ui_thread(_apply)()
        except Exception:
            pass

    def set_adblock(self, enabled):
        self.adblock_enabled = enabled

    def clear_proxy(self):
        try:
            ProxyController = self._autoclass("androidx.webkit.ProxyController")
            ProxyController.getInstance().clearProxyOverride(
                self._autoclass("java.util.concurrent.Executors").newSingleThreadExecutor(),
                self._autoclass("java.lang.Runnable")(),
            )
        except Exception:
            pass
        self._current_proxy = None


# ----------------------------------------------------------------------
# Bottom navigation
# ----------------------------------------------------------------------
class BottomNavBar(BoxLayout):
    def __init__(self, on_select, **kwargs):
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(58),
            padding=[dp(8), dp(6)],
            spacing=dp(6),
            **kwargs,
        )
        with self.canvas.before:
            Color(*NAV_BG)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            Color(*CARD_BORDER)
            self._top_line = Line(points=[self.x, self.top, self.right, self.top], width=dp(1.1))
        self.bind(pos=self._sync, size=self._sync)

        self.buttons = {}
        for key, label in [("home", "Home"), ("download", "Downloads"),
                            ("proxy", "Proxy"), ("profile", "Profile")]:
            btn = NeonButton(text=label, active=(key == "home"), radius=dp(12), font_size=sp(12))
            btn.bind(on_release=lambda _, k=key: on_select(k))
            self.buttons[key] = btn
            self.add_widget(btn)

    def set_current(self, active_key):
        for k, b in self.buttons.items():
            b.set_active(k == active_key)

    def _sync(self, *_):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._top_line.points = [self.x, self.top, self.right, self.top]


# ----------------------------------------------------------------------
# Home screen
# ----------------------------------------------------------------------
class HomeScreen(Screen):
    def __init__(self, webview_ctrl, **kwargs):
        super().__init__(**kwargs)
        self.webview_ctrl = webview_ctrl
        self.toggle_on = False

        root = FloatLayout(size_hint=(1, 1))

        with root.canvas.before:
            Color(*BG_DARK)
            self._bg_rect = Rectangle(pos=root.pos, size=root.size)
        root.bind(
            pos=lambda _, val: setattr(self._bg_rect, "pos", val),
            size=lambda _, val: setattr(self._bg_rect, "size", val),
        )

        bg_img_path = _asset_path("home_bg.jpg")
        if os.path.exists(bg_img_path):
            root.add_widget(Image(
                source=bg_img_path, allow_stretch=True, keep_ratio=False,
                size_hint=(1, 1), pos_hint={"x": 0, "y": 0},
            ))

        content = BoxLayout(
            orientation="vertical",
            padding=[dp(18), dp(16), dp(18), dp(14)],
            spacing=dp(12),
            size_hint=(1, 1),
        )

        # top row: menu + info icon (purely navigational placeholders)
        top_row = BoxLayout(size_hint_y=None, height=dp(44))
        self.menu_btn = NeonButton(
            text="=", size_hint=(None, None), size=(dp(44), dp(44)),
            active=False, radius=dp(22), font_size=sp(16),
        )
        self.menu_btn.bind(on_release=lambda *_: self.open_menu())
        top_row.add_widget(self.menu_btn)
        top_row.add_widget(BoxLayout())  # spacer
        self.about_btn = NeonButton(
            text="i", size_hint=(None, None), size=(dp(44), dp(44)),
            active=False, radius=dp(22), font_size=sp(16),
        )
        self.about_btn.bind(on_release=lambda *_: self.open_about())
        top_row.add_widget(self.about_btn)
        content.add_widget(top_row)

        # logo + title, pinned right at the top (full logo image, not cropped)
        logo_path = _asset_path("logo.png")
        logo_box = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(160), spacing=dp(4))
        if os.path.exists(logo_path):
            logo_box.add_widget(Image(source=logo_path, size_hint=(1, 1), allow_stretch=True, keep_ratio=True))
        else:
            logo_box.add_widget(Label(text="[LOGO]", color=TEXT_MUTED, font_size=sp(14)))
        content.add_widget(logo_box)

        title_box = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(52))
        title_box.add_widget(Label(text="Apex Creator", bold=True, color=TEXT_LIGHT, font_size=sp(22)))
        title_box.add_widget(Label(text="Browser", bold=True, color=TEXT_MUTED, font_size=sp(13)))
        content.add_widget(title_box)

        # flexible spacer: pushes the search bar + toggle down to the bottom,
        # leaving the middle of the wallpaper/artwork fully visible
        content.add_widget(BoxLayout(size_hint_y=1))

        # search / URL bar
        url_card = NeonCard(orientation="horizontal", size_hint_y=None, height=dp(50),
                             padding=[dp(14), dp(6)], spacing=dp(8), radius=dp(25))
        self.url_input = TextInput(
            text="", hint_text="Search or enter URL", multiline=False,
            background_color=(0, 0, 0, 0), foreground_color=TEXT_LIGHT,
            hint_text_color=TEXT_MUTED, cursor_color=PURPLE_GLOW, font_size=sp(13),
        )
        self.url_input.bind(on_text_validate=lambda *_: self.open_target())
        self.star_btn = NeonButton(text="*", size_hint=(None, None), size=(dp(36), dp(36)),
                                    active=False, radius=dp(18), font_size=sp(14))
        self.star_btn.bind(on_release=lambda *_: self.toggle_bookmark())
        go_btn = NeonButton(text="GO", size_hint=(None, None), size=(dp(52), dp(36)),
                             active=True, radius=dp(18), font_size=sp(12))
        go_btn.bind(on_release=lambda *_: self.open_target())
        url_card.add_widget(self.url_input)
        url_card.add_widget(self.star_btn)
        url_card.add_widget(go_btn)
        content.add_widget(url_card)

        # decorative START / OFF toggle -> no automation behind it
        toggle_card = NeonCard(orientation="horizontal", size_hint_y=None, height=dp(48),
                                padding=dp(5), spacing=dp(5), radius=dp(24))
        self.btn_start = NeonButton(text="START", active=True, radius=dp(19), font_size=sp(12))
        self.btn_off = NeonButton(text="OFF", active=False, bg_rgba=RED_OFF, radius=dp(19), font_size=sp(12))
        self.btn_start.bind(on_release=lambda *_: self.set_toggle(True))
        self.btn_off.bind(on_release=lambda *_: self.set_toggle(False))
        toggle_card.add_widget(self.btn_start)
        toggle_card.add_widget(self.btn_off)
        content.add_widget(toggle_card)

        self.status_lbl = Label(text="", color=TEXT_MUTED, font_size=sp(12),
                                 size_hint_y=None, height=dp(20))
        content.add_widget(self.status_lbl)

        root.add_widget(content)
        self.add_widget(root)

        self.last_url = ""
        self.webview_ctrl.on_page_loaded = self._on_page_loaded

    def set_toggle(self, on):
        self.toggle_on = on
        self.btn_start.set_active(on)
        self.btn_off.set_active(not on, custom_bg=RED_OFF if not on else None)

    def open_target(self):
        raw = (self.url_input.text or "").strip()
        if not raw:
            raw = DEFAULT_HOME_URL
        settings = load_settings()
        template = SEARCH_ENGINES.get(settings.get("search_engine", "Google"),
                                       SEARCH_ENGINES["Google"])
        if " " in raw or "." not in raw:
            target = template.format(quote(raw))
        elif not raw.startswith(("http://", "https://")):
            target = "https://" + raw
        else:
            target = raw
        ok = self.webview_ctrl.show_url(target)
        if not ok:
            self.status_lbl.text = "Browser unavailable: {}".format(
                self.webview_ctrl.last_error or "Android only")

    def _on_page_loaded(self, url, title):
        """Called by the WebView controller every time a page finishes
        loading: keeps the URL bar, history, and star icon in sync."""
        self.last_url = url
        self.url_input.text = url
        add_history_entry(url, title)
        self._refresh_star()

    def _refresh_star(self):
        bookmarks = load_bookmarks()
        is_bookmarked = any(b.get("url") == (self.last_url or self.url_input.text) for b in bookmarks)
        self.star_btn.set_active(is_bookmarked)

    def toggle_bookmark(self):
        url = (self.last_url or self.url_input.text or "").strip()
        if not url:
            return
        bookmarks = load_bookmarks()
        existing = [b for b in bookmarks if b.get("url") == url]
        if existing:
            bookmarks = [b for b in bookmarks if b.get("url") != url]
            self.status_lbl.text = "Removed from bookmarks."
        else:
            bookmarks.insert(0, {"url": url, "title": url})
            self.status_lbl.text = "Added to bookmarks."
        save_bookmarks(bookmarks)
        self._refresh_star()

    def open_menu(self):
        content = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(14))
        actions = {
            "Bookmarks": self.open_bookmarks,
            "History": self.open_history,
            "Settings": lambda: App.get_running_app().switch_tab("profile"),
        }
        for label, action in actions.items():
            b = NeonButton(text=label, active=False, radius=dp(10), size_hint_y=None, height=dp(42))
            b.bind(on_release=lambda _, a=action: a())
            content.add_widget(b)
        popup = Popup(title="Menu", content=content, size_hint=(0.7, 0.55))
        for b in content.children:
            b.bind(on_release=lambda *_: popup.dismiss())
        popup.open()

    def _build_link_list_popup(self, title, entries, empty_text, show_clear=None):
        root = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        scroll = ScrollView(do_scroll_x=False)
        box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None, padding=dp(2))
        box.bind(minimum_height=box.setter("height"))

        popup = Popup(title=title, content=root, size_hint=(0.88, 0.75))

        if not entries:
            box.add_widget(Label(text=empty_text, color=TEXT_MUTED, font_size=sp(13),
                                  size_hint_y=None, height=dp(50)))
        for entry in entries:
            row = NeonButton(text=entry.get("title", entry.get("url", "")), active=False,
                              radius=dp(10), size_hint_y=None, height=dp(40), font_size=sp(12))
            row.bind(on_release=lambda _, u=entry.get("url", ""): (
                setattr(self.url_input, "text", u), popup.dismiss(), self.open_target()))
            box.add_widget(row)
        scroll.add_widget(box)
        root.add_widget(scroll)

        if show_clear:
            clear_btn = NeonButton(text="Clear all", active=False, bg_rgba=RED_OFF, radius=dp(10),
                                    size_hint_y=None, height=dp(38), font_size=sp(12))
            clear_btn.bind(on_release=lambda *_: (show_clear(), popup.dismiss()))
            root.add_widget(clear_btn)

        popup.open()

    def open_bookmarks(self):
        self._build_link_list_popup(
            "Bookmarks", load_bookmarks(), "No bookmarks yet. Tap * next to GO to save a page.")

    def open_history(self):
        def _clear():
            clear_history()
        self._build_link_list_popup(
            "History", load_history(), "No history yet.", show_clear=_clear)

    def open_about(self):
        popup = Popup(
            title="Apex Creator Browser",
            content=Label(text="Version {}\nA simple in-app browser.".format(APP_VERSION)),
            size_hint=(0.7, 0.35),
        )
        popup.open()


# ----------------------------------------------------------------------
# Downloads screen
# ----------------------------------------------------------------------
class DownloadScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        layout = BoxLayout(orientation="vertical", spacing=dp(10), padding=[dp(14), dp(14), dp(14), dp(10)])
        layout.add_widget(Label(text="DOWNLOADS", bold=True, font_size=sp(20), color=TEXT_LIGHT,
                                 size_hint_y=None, height=dp(40), halign="left"))

        refresh_btn = NeonButton(text="Refresh", active=True, radius=dp(12), font_size=sp(13),
                                  size_hint_y=None, height=dp(40))
        refresh_btn.bind(on_release=lambda *_: self.refresh())
        layout.add_widget(refresh_btn)

        self.scroll = ScrollView(do_scroll_x=False)
        self.list_box = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None, padding=dp(4))
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.scroll.add_widget(self.list_box)
        layout.add_widget(self.scroll)
        self.add_widget(layout)

    def on_pre_enter(self, *_):
        self.refresh()

    def refresh(self):
        self.list_box.clear_widgets()
        folder = _downloads_dir()
        try:
            entries = sorted(os.listdir(folder), key=lambda f: os.path.getmtime(os.path.join(folder, f)),
                              reverse=True)
        except Exception:
            entries = []

        if not entries:
            self.list_box.add_widget(Label(
                text="No downloads yet. Files you download in the browser will appear here.",
                color=TEXT_MUTED, font_size=sp(13), size_hint_y=None, height=dp(60)))
            return

        for name in entries:
            full_path = os.path.join(folder, name)
            row = NeonCard(orientation="horizontal", size_hint_y=None, height=dp(56),
                            padding=dp(10), spacing=dp(8), radius=dp(14))
            try:
                size_txt = _human_size(os.path.getsize(full_path))
            except Exception:
                size_txt = ""
            info = BoxLayout(orientation="vertical")
            info.add_widget(Label(text=name, color=TEXT_LIGHT, font_size=sp(13),
                                   halign="left", valign="middle", shorten=True))
            info.add_widget(Label(text=size_txt, color=TEXT_MUTED, font_size=sp(11),
                                   halign="left", valign="middle"))
            del_btn = NeonButton(text="Delete", size_hint=(None, None), size=(dp(70), dp(34)),
                                  active=False, bg_rgba=RED_OFF, radius=dp(10), font_size=sp(11))
            del_btn.bind(on_release=lambda _, p=full_path: self.delete_file(p))
            row.add_widget(info)
            row.add_widget(del_btn)
            self.list_box.add_widget(row)

    def delete_file(self, path):
        try:
            os.remove(path)
        except Exception:
            pass
        self.refresh()


# ----------------------------------------------------------------------
# Proxy screen
# ----------------------------------------------------------------------
class ProxyScreen(Screen):
    def __init__(self, webview_ctrl, **kwargs):
        super().__init__(**kwargs)
        self.webview_ctrl = webview_ctrl
        self.selected_proto = "SOCKS5"
        self.profiles = []

        root = BoxLayout(orientation="vertical", spacing=dp(8), padding=[dp(14), dp(12), dp(14), dp(8)])
        root.add_widget(Label(text="Apex Proxy", bold=True, font_size=sp(19), color=TEXT_LIGHT,
                               size_hint_y=None, height=dp(38), halign="left"))

        scroll = ScrollView(do_scroll_x=False)
        inner = BoxLayout(orientation="vertical", spacing=dp(10), size_hint_y=None)
        inner.bind(minimum_height=inner.setter("height"))

        card = NeonCard(orientation="vertical", padding=dp(12), spacing=dp(8), radius=dp(20),
                         size_hint_y=None)
        card.bind(minimum_height=card.setter("height"))
        card.add_widget(Label(text="Add new proxy profile", bold=True, font_size=sp(15),
                               color=TEXT_LIGHT, size_hint_y=None, height=dp(28), halign="left"))

        proto_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        self.btn_socks5 = NeonButton(text="SOCKS5", active=True, radius=dp(12), font_size=sp(13))
        self.btn_http = NeonButton(text="HTTP", active=False, radius=dp(12), font_size=sp(13))
        self.btn_socks5.bind(on_release=lambda *_: self.set_proto("SOCKS5"))
        self.btn_http.bind(on_release=lambda *_: self.set_proto("HTTP"))
        proto_row.add_widget(self.btn_socks5)
        proto_row.add_widget(self.btn_http)
        card.add_widget(proto_row)

        self.inp_name = labeled_input("Profile name")
        self.inp_host = labeled_input("Server host / IP")
        self.inp_port = labeled_input("Port", default="1080")
        self.inp_user = labeled_input("Username (optional)")
        self.inp_pass = labeled_input("Password (optional)")

        hp_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        self.inp_host.size_hint_x = 0.65
        self.inp_port.size_hint_x = 0.35
        hp_row.add_widget(self.inp_host)
        hp_row.add_widget(self.inp_port)

        card.add_widget(self.inp_name)
        card.add_widget(hp_row)
        card.add_widget(self.inp_user)
        card.add_widget(self.inp_pass)

        btn_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        ping_btn = NeonButton(text="Test Ping", active=False, radius=dp(12), font_size=sp(13))
        save_btn = NeonButton(text="Save", active=True, radius=dp(12), font_size=sp(13))
        ping_btn.bind(on_release=lambda *_: self.on_ping())
        save_btn.bind(on_release=lambda *_: self.on_save())
        btn_row.add_widget(ping_btn)
        btn_row.add_widget(save_btn)
        card.add_widget(btn_row)

        self.status_lbl = Label(text="No proxy active.", color=TEXT_MUTED, font_size=sp(12),
                                 size_hint_y=None, height=dp(28), halign="left")
        self.status_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        card.add_widget(self.status_lbl)

        inner.add_widget(card)

        self.list_card = NeonCard(orientation="vertical", padding=dp(12), spacing=dp(6), radius=dp(18),
                                   size_hint_y=None)
        self.list_card.bind(minimum_height=self.list_card.setter("height"))
        self._render_list()
        inner.add_widget(self.list_card)

        scroll.add_widget(inner)
        root.add_widget(scroll)
        self.add_widget(root)

    def set_proto(self, proto):
        self.selected_proto = proto
        self.btn_socks5.set_active(proto == "SOCKS5")
        self.btn_http.set_active(proto == "HTTP")

    def _apply_proxy(self, proto, host, port):
        h = (host or "").strip()
        p = (port or "").strip()
        if not h or not p:
            return "Host and port required."
        # Python-level processes (requests/urllib) route through these:
        os.environ["HTTP_PROXY"] = "http://{}:{}".format(h, p)
        os.environ["HTTPS_PROXY"] = "http://{}:{}".format(h, p)
        msg = "Saved {} ({}:{}).".format(proto, h, p)
        if platform == "android":
            try:
                from jnius import autoclass
                System = autoclass("java.lang.System")
                System.setProperty("http.proxyHost", h)
                System.setProperty("http.proxyPort", p)
                System.setProperty("https.proxyHost", h)
                System.setProperty("https.proxyPort", p)
                if proto == "SOCKS5":
                    System.setProperty("socksProxyHost", h)
                    System.setProperty("socksProxyPort", p)
            except Exception as exc:
                msg += " System proxy error: {}".format(exc)
            ok, wv_msg = self.webview_ctrl.apply_proxy(h, p, proto)
            msg += " " + wv_msg
        return msg

    def on_ping(self):
        import socket
        import time
        h = (self.inp_host.text or "").strip()
        try:
            p = int((self.inp_port.text or "").strip())
        except ValueError:
            self.status_lbl.text = "Invalid port."
            return
        t0 = time.monotonic()
        try:
            with socket.create_connection((h, p), timeout=3.0):
                self.status_lbl.text = "Ping OK ({} ms)".format(int((time.monotonic() - t0) * 1000))
        except Exception as exc:
            self.status_lbl.text = "Ping failed: {}".format(exc)

    def on_save(self):
        prof = {
            "name": (self.inp_name.text or "").strip() or "{} Server".format(self.selected_proto),
            "proto": self.selected_proto,
            "host": (self.inp_host.text or "").strip(),
            "port": (self.inp_port.text or "").strip(),
        }
        self.status_lbl.text = self._apply_proxy(prof["proto"], prof["host"], prof["port"])
        if prof["host"] and prof["port"]:
            self.profiles.insert(0, prof)
            self._render_list()

    def _render_list(self):
        self.list_card.clear_widgets()
        if not self.profiles:
            self.list_card.add_widget(Label(text="No server profile added", bold=True, color=TEXT_LIGHT,
                                             font_size=sp(14), size_hint_y=None, height=dp(30)))
            self.list_card.add_widget(Label(text="Add your proxy server details above.",
                                             color=TEXT_MUTED, font_size=sp(12),
                                             size_hint_y=None, height=dp(24)))
            return
        for prof in self.profiles:
            row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
            lbl = Label(text="{} ({}) - {}:{}".format(prof["name"], prof["proto"], prof["host"], prof["port"]),
                        color=TEXT_LIGHT, font_size=sp(12), halign="left")
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
            use_btn = NeonButton(text="Use", size_hint=(None, None), size=(dp(64), dp(34)),
                                  active=True, radius=dp(10), font_size=sp(12))
            use_btn.bind(on_release=lambda _, p=prof: setattr(
                self.status_lbl, "text", self._apply_proxy(p["proto"], p["host"], p["port"])))
            row.add_widget(lbl)
            row.add_widget(use_btn)
            self.list_card.add_widget(row)


# ----------------------------------------------------------------------
# Profile screen
# ----------------------------------------------------------------------
class ProfileScreen(Screen):
    def __init__(self, webview_ctrl, **kwargs):
        super().__init__(**kwargs)
        self.webview_ctrl = webview_ctrl
        self.settings = load_settings()
        self.wallpaper_on = bool(self.settings.get("wallpaper_on", True))

        layout = BoxLayout(orientation="vertical", spacing=dp(10), padding=[dp(14), dp(14), dp(14), dp(10)])
        layout.add_widget(Label(text="PROFILE", bold=True, font_size=sp(20), color=TEXT_LIGHT,
                                 size_hint_y=None, height=dp(40), halign="left"))

        card = NeonCard(orientation="vertical", padding=dp(14), spacing=dp(10), radius=dp(18),
                         size_hint_y=None, height=dp(130))
        self.info_lbl = Label(text="", color=TEXT_LIGHT, font_size=sp(13), halign="left", valign="top")
        self.info_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], val[1])))
        card.add_widget(self.info_lbl)
        layout.add_widget(card)

        settings_card = NeonCard(orientation="vertical", padding=dp(14), spacing=dp(10), radius=dp(18),
                                  size_hint_y=None)
        settings_card.bind(minimum_height=settings_card.setter("height"))

        def toggle_row(label_text, active, on_toggle):
            row = BoxLayout(size_hint_y=None, height=dp(40))
            row.add_widget(Label(text=label_text, color=TEXT_LIGHT, font_size=sp(13)))
            btn = NeonButton(text="ON" if active else "OFF", size_hint=(None, None),
                              size=(dp(64), dp(34)), active=active, radius=dp(10), font_size=sp(12))
            btn.bind(on_release=lambda *_: on_toggle(btn))
            row.add_widget(btn)
            settings_card.add_widget(row)
            return btn

        self.wall_btn = toggle_row("Home screen wallpaper", self.wallpaper_on, self._on_wallpaper_toggle)

        self.adblock_btn = toggle_row(
            "Ad / tracker block", bool(self.settings.get("adblock", True)), self._on_adblock_toggle)

        self.dark_btn = toggle_row(
            "Dark mode for web pages", bool(self.settings.get("dark_pages", False)), self._on_dark_toggle)

        # search engine: tap to cycle through Google / Bing / DuckDuckGo
        engine_row = BoxLayout(size_hint_y=None, height=dp(40))
        engine_row.add_widget(Label(text="Search engine", color=TEXT_LIGHT, font_size=sp(13)))
        self.engine_btn = NeonButton(
            text=self.settings.get("search_engine", "Google"), size_hint=(None, None),
            size=(dp(120), dp(34)), active=True, radius=dp(10), font_size=sp(12))
        self.engine_btn.bind(on_release=lambda *_: self._cycle_engine())
        engine_row.add_widget(self.engine_btn)
        settings_card.add_widget(engine_row)

        clear_btn = NeonButton(text="Clear downloads cache", active=False, radius=dp(10),
                                font_size=sp(12), size_hint_y=None, height=dp(38))
        clear_btn.bind(on_release=lambda *_: self.clear_cache())
        settings_card.add_widget(clear_btn)

        clear_hist_btn = NeonButton(text="Clear browsing history", active=False, bg_rgba=RED_OFF,
                                     radius=dp(10), font_size=sp(12), size_hint_y=None, height=dp(38))
        clear_hist_btn.bind(on_release=lambda *_: clear_history())
        settings_card.add_widget(clear_hist_btn)

        layout.add_widget(settings_card)
        self.add_widget(layout)

    def on_pre_enter(self, *_):
        self.info_lbl.text = (
            "Apex Creator Browser\nVersion: {}\nDownloads folder:\n{}".format(
                APP_VERSION, _downloads_dir())
        )

    def _save(self):
        save_settings(self.settings)

    def _on_wallpaper_toggle(self, btn):
        self.wallpaper_on = not self.wallpaper_on
        btn.text = "ON" if self.wallpaper_on else "OFF"
        btn.set_active(self.wallpaper_on)
        self.settings["wallpaper_on"] = self.wallpaper_on
        self._save()
        app = App.get_running_app()
        if hasattr(app, "home_screen"):
            # toggle visibility of the wallpaper Image widget (first non-content child)
            home_root = app.home_screen.children[0]
            for child in home_root.children:
                if isinstance(child, Image):
                    child.opacity = 1 if self.wallpaper_on else 0

    def _on_adblock_toggle(self, btn):
        enabled = not self.webview_ctrl.adblock_enabled
        btn.text = "ON" if enabled else "OFF"
        btn.set_active(enabled)
        self.webview_ctrl.set_adblock(enabled)
        self.settings["adblock"] = enabled
        self._save()

    def _on_dark_toggle(self, btn):
        enabled = not self.webview_ctrl.dark_pages_enabled
        btn.text = "ON" if enabled else "OFF"
        btn.set_active(enabled)
        self.webview_ctrl.set_dark_pages(enabled)
        self.settings["dark_pages"] = enabled
        self._save()

    def _cycle_engine(self):
        names = list(SEARCH_ENGINES.keys())
        current = self.settings.get("search_engine", "Google")
        next_name = names[(names.index(current) + 1) % len(names)] if current in names else names[0]
        self.settings["search_engine"] = next_name
        self.engine_btn.text = next_name
        self._save()

    def clear_cache(self):
        folder = _downloads_dir()
        for name in os.listdir(folder):
            try:
                os.remove(os.path.join(folder, name))
            except Exception:
                pass


# ----------------------------------------------------------------------
# App
# ----------------------------------------------------------------------
class ApexBrowserApp(App):
    def build(self):
        Window.clearcolor = BG_DARK
        Window.bind(on_keyboard=self._on_keyboard)

        self.webview_ctrl = AndroidWebViewController(
            on_visibility_change=self._on_webview_vis,
            on_download=self._on_download,
        )

        root = BoxLayout(orientation="vertical", size_hint=(1, 1))
        self.sm = ScreenManager()
        self.home_screen = HomeScreen(self.webview_ctrl, name="home")
        self.download_screen = DownloadScreen(name="download")
        self.proxy_screen = ProxyScreen(self.webview_ctrl, name="proxy")
        self.profile_screen = ProfileScreen(self.webview_ctrl, name="profile")

        self.sm.add_widget(self.home_screen)
        self.sm.add_widget(self.download_screen)
        self.sm.add_widget(self.proxy_screen)
        self.sm.add_widget(self.profile_screen)

        self.nav = BottomNavBar(on_select=self.switch_tab)
        root.add_widget(self.sm)
        root.add_widget(self.nav)
        return root

    def _on_keyboard(self, _window, key, *_args):
        if key == 27:  # Android back button
            if self.webview_ctrl.visible:
                self.webview_ctrl.go_back_or_close()
                return True
            if self.sm.current != "home":
                self.switch_tab("home")
                return True
        return False

    def _on_webview_vis(self, is_vis):
        pass

    def _on_download(self, filename):
        if self.sm.current == "download":
            self.download_screen.refresh()

    def switch_tab(self, tab_name):
        self.sm.current = tab_name
        self.nav.set_current(tab_name)
        if tab_name != "home":
            self.webview_ctrl.hide()


if __name__ == "__main__":
    ApexBrowserApp().run()
