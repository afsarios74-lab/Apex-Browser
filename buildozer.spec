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

android.permissions = INTERNET,ACCESS_NETWORK_STATE,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE

android.api = 34
android.minapi = 21
android.ndk = 25b

android.gradle_dependencies = androidx.webkit:webkit:1.8.0
android.enable_androidx = True

android.archs = arm64-v8a

[buildozer]
log_level = 2
warn_on_root = 1
