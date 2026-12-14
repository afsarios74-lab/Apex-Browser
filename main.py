import os
import random
import json
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.core.window import Window
from kivy.utils import get_color_from_hex
from jnius import autoclass, cast
from android.runnable import run_on_ui_thread
from android.webkit import WebSettings, WebView, WebSettingsCompat
from android.view import View, ViewGroup
from android.os import Bundle
from java.lang import String

# --- CONFIGURATION & THEME ---
DATA_FILE = '/sdcard/apex_proxy.json'
BG_COLOR = '#0F0F0F'
CARD_BG = '#1E1E1E'
PRIMARY = '#6200EA'
TEXT_MAIN = '#FFFFFF'
TEXT_SEC = '#AAAAAA'
INPUT_BG = '#2C2C2C'

class MyWebView(WebView):
    """Custom WebView with advanced spoofing and proxy support"""
    def __init__(self, context, **kwargs):
        super(MyWebView, self).__init__(context, **kwargs)
        self.setup_settings()

    def setup_settings(self):
        settings = self.getSettings()
        settings.setJavaScriptEnabled(True)
        settings.setDomStorageEnabled(True)
        settings.setAllowFileAccess(False)
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE)
        
        # Force Dark Mode for sites that support it
        try:
            WebSettingsCompat.setForceDark(settings, WebSettingsCompat.FORCE_DARK_ON)
        except Exception:
            pass

    def generate_random_ua(self):
        """Randomizes Device Identity to bypass fingerprinting"""
        devices = [
            "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Mobile Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
            "Mozilla/5.0 (Linux; Android 12; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Mobile Safari/537.36",
            "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1"
        ]
        return random.choice(devices)

    def load_fresh_session(self, url, proxy_config=None):
        """Applies proxy if provided and loads URL fresh"""
        if proxy_config:
            host = proxy_config.get('host', '')
            port = proxy_config.get('port', '')
            if host and port:
                self.apply_proxy(host, port)
        
        self.loadUrl(url)

    def apply_proxy(self, host, port):
        """Applies system-level or webview-level proxy"""
        try:
            # Try setting via standard Java properties first
            System = autoclass('java.lang.System')
            System.setProperty("http.proxyHost", host)
            System.setProperty("http.proxyPort", port)
            System.setProperty("https.proxyHost", host)
            System.setProperty("https.proxyPort", port)
            
            # Also try WebView specific settings if available in newer Android versions
            settings = self.getSettings()
            # Note: Standard Kivy WebView wrapper might not expose setProxy directly without reflection
            # But the System.setProperty usually works for the underlying network stack
        except Exception as e:
            print(f"Proxy Error: {e}")

class BrowserScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.webview = None
        self.url_input = None
        self.current_url = "https://accounts.google.com"
        self.proxy_config = {}
        
        layout = BoxLayout(orientation='vertical', size_hint=(1, 1))
        
        # Top Bar
        top_bar = BoxLayout(size_hint_y=0.08, height=50, spacing=5, padding=5)
        top_bar.background_color = get_color_from_hex(BG_COLOR)
        
        btn_back = Button(text="◀", size_hint_x=0.1, background_color=get_color_from_hex(CARD_BG), color=get_color_from_hex(TEXT_MAIN))
        btn_fwd = Button(text="▶", size_hint_x=0.1, background_color=get_color_from_hex(CARD_BG), color=get_color_from_hex(TEXT_MAIN))
        btn_ref = Button(text="↻", size_hint_x=0.1, background_color=get_color_from_hex(CARD_BG), color=get_color_from_hex(TEXT_MAIN))
        btn_new = Button(text="+ New", size_hint_x=0.15, background_color=get_color_from_hex(PRIMARY), color=get_color_from_hex(TEXT_MAIN))
        
        self.url_input = TextInput(hint_text="Enter URL...", multiline=False, 
                                   background_normal='', background_color=get_color_from_hex(INPUT_BG), 
                                   foreground_color=get_color_from_hex(TEXT_MAIN))
        self.url_input.bind(on_text_validate=self.load_url)
        
        btn_go = Button(text="GO", size_hint_x=0.1, background_color=get_color_from_hex(PRIMARY), color=get_color_from_hex(TEXT_MAIN))
        btn_go.bind(on_press=self.load_url)

        top_bar.add_widget(btn_back)
        top_bar.add_widget(btn_fwd)
        top_bar.add_widget(btn_ref)
        top_bar.add_widget(self.url_input)
        top_bar.add_widget(btn_go)
        
        btn_back.bind(on_press=self.on_back)
        btn_fwd.bind(on_press=self.on_forward)
        btn_ref.bind(on_press=self.on_refresh)
        btn_new.bind(on_press=self.new_tab)

        layout.add_widget(top_bar)
        
        # Container for WebView
        self.container = BoxLayout(size_hint_y=0.9)
        layout.add_widget(self.container)
        
        self.add_widget(layout)

    def on_enter(self):
        """Called when switching to this screen - Ensures Fresh Start"""
        # Clear previous webview to prevent memory leaks and ensure clean state
        if hasattr(self, 'webview_container'):
            self.remove_widget(self.webview_container)
        
        self.webview_container = BoxLayout(size_hint_y=0.9)
        self.add_widget(self.webview_container)
        
        # Create fresh webview
        self.webview = MyWebView(App.get_running_app().root.context)
        self.webview_container.add_widget(self.webview)
        
        # Apply Spoofing
        ua = self.webview.generate_random_ua()
        self.webview.getSettings().setUserAgentString(ua)
        
        # Load URL with Proxy if configured
        self.webview.load_fresh_session(self.current_url, self.proxy_config)
        self.url_input.text = self.current_url

    def load_url(self, *args):
        url = self.url_input.text.strip()
        if not url.startswith(('http://', 'https://')):
            url = "https://" + url
        self.current_url = url
        self.webview.load_fresh_session(url, self.proxy_config)

    def new_tab(self, *args):
        """Simulates new tab by reloading fresh session"""
        self.show_toast("Fresh Session Started")
        self.webview.stopLoading()
        self.load_url() 

    def show_toast(self, msg):
        ctx = App.get_running_app().root.context
        Toast = autoclass('android.widget.Toast')
        Toast.makeText(ctx, msg, Toast.LENGTH_SHORT).show()

    def on_back(self, *args):
        self.webview.goBack()
    def on_forward(self, *args):
        self.webview.goForward()
    def on_refresh(self, *args):
        self.webview.reload()

class ProxyScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.load_proxy()
        
        layout = BoxLayout(orientation='vertical', padding=20, spacing=20, size_hint=(1, 1))
        
        layout.add_widget(Label(text="Proxy Configuration", font_size=22, bold=True, color=get_color_from_hex(PRIMARY)))
        
        lbl_host = Label(text="Host", color=get_color_from_hex(TEXT_SEC))
        self.host_in = TextInput(multiline=False, hint_text="127.0.0.1", background_normal='', background_color=get_color_from_hex(INPUT_BG), foreground_color=get_color_from_hex(TEXT_MAIN))
        
        lbl_port = Label(text="Port", color=get_color_from_hex(TEXT_SEC))
        self.port_in = TextInput(multiline=False, hint_text="8080", input_filter='digits', background_normal='', background_color=get_color_from_hex(INPUT_BG), foreground_color=get_color_from_hex(TEXT_MAIN))
        
        btn_save = Button(text="SAVE & CONNECT", size_hint_y=0.1, background_color=get_color_from_hex(PRIMARY), color=get_color_from_hex(TEXT_MAIN))
        btn_save.bind(on_press=self.save_proxy)
        
        layout.add_widget(lbl_host); layout.add_widget(self.host_in)
        layout.add_widget(lbl_port); layout.add_widget(self.port_in)
        layout.add_widget(btn_save)
        
        self.add_widget(layout)

    def load_proxy(self):
        """Load saved proxy from file"""
        global DATA_FILE
        try:
            if os.path.exists(DATA_FILE):
                with open(DATA_FILE, 'r') as f:
                    self.proxy_config = json.load(f)
                    self.host_in.text = self.proxy_config.get('host', '')
                    self.port_in.text = str(self.proxy_config.get('port', ''))
        except:
            pass

    def save_proxy(self, *args):
        if self.host_in.text and self.port_in.text:
            self.proxy_config = {'host': self.host_in.text, 'port': int(self.port_in.text)}
            # Save to file
            try:
                with open(DATA_FILE, 'w') as f:
                    json.dump(self.proxy_config, f)
            except:
                pass
            
            # Update current browser instance if active
            root = App.get_running_app().root
            if root.current == 'browser':
                browser_screen = root.get_screen('browser')
                browser_screen.proxy_config = self.proxy_config
            
            root.current = 'browser'
            self.show_toast("Proxy Set! Switching to Browser...")
        else:
            self.show_toast("Please fill Host and Port")

    def show_toast(self, msg):
        ctx = App.get_running_app().root.context
        Toast = autoclass('android.widget.Toast')
        Toast.makeText(ctx, msg, Toast.LENGTH_SHORT).show()

class HomeScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        layout = BoxLayout(orientation='vertical', padding=20, spacing=20, size_hint=(1, 1))
        
        title = Label(text="Apex Creator Browser", font_size=28, bold=True, color=get_color_from_hex(PRIMARY))
        layout.add_widget(title)
        
        options = [
            ("🌐 Open Browser", "browser"),
            ("🔒 Proxy Settings", "proxy"),
            ("👤 Profile & History", "profile")
        ]
        
        for text, screen_name in options:
            btn = Button(text=text, size_hint_y=0.15, background_color=get_color_from_hex(CARD_BG), color=get_color_from_hex(TEXT_MAIN))
            btn.bind(on_press=lambda *args, s=screen_name: App.get_running_app().root.current = s)
            layout.add_widget(btn)
            
        self.add_widget(layout)

class ProfileScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        layout = BoxLayout(orientation='vertical', padding=20, spacing=20, size_hint=(1, 1))
        layout.add_widget(Label(text="Profile", font_size=22, bold=True, color=get_color_from_hex(PRIMARY)))
        
        history_label = Label(text="Recent History:", color=get_color_from_hex(TEXT_SEC))
        layout.add_widget(history_label)
        
        for i in range(5):
            item = Label(text=f"account_{random.randint(100,999)}@gmail.com", color=get_color_from_hex(TEXT_MAIN))
            layout.add_widget(item)
            
        self.add_widget(layout)

class ApexBrowserApp(App):
    def build(self):
        self.title = "Apex Creator Browser"
        Window.clearcolor = get_color_from_hex(BG_COLOR)
        
        sm = ScreenManager()
        sm.add_widget(HomeScreen(name='home'))
        sm.add_widget(BrowserScreen(name='browser'))
        sm.add_widget(ProxyScreen(name='proxy'))
        sm.add_widget(ProfileScreen(name='profile'))
        
        return sm

if __name__ == '__main__':
    ApexBrowserApp().run()
