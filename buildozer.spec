[app]

title = Apex Creator Browser
package.name = apexcreatorbrowser
package.domain = org.apexcreator

source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas
source.include_patterns = assets/*

version = 1.0.0

requirements = python3,kivy

orientation = portrait
fullscreen = 0

icon.filename = %(source.dir)s/assets/logo.png
presplash.filename = %(source.dir)s/assets/home_bg.jpg

# ---------------------------------------------------------------------
# Android specifics
# ---------------------------------------------------------------------
android.permissions = INTERNET,ACCESS_NETWORK_STATE,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE

# API/SDK/NDK: leave at buildozer defaults unless you have a reason to pin them.
android.api = 33
android.minapi = 21
android.ndk = 25b

# Needed for WebView proxy support (ProxyController) used by the Proxy screen.
# If this dependency ever fails to resolve, you can comment it out: the app
# still works, it just shows "WebView proxy needs androidx.webkit" in the
# status line instead of actually routing the WebView through the proxy.
android.gradle_dependencies = androidx.webkit:webkit:1.8.0
android.enable_androidx = True

android.archs = arm64-v8a, armeabi-v7a

# Accept the Android SDK license automatically during CI builds.
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
