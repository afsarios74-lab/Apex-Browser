# Apex Creator Browser

A simple Android browser app built with Kivy (in-app WebView, downloads list,
proxy profiles, profile screen, bookmarks, history, ad-block and dark mode).

## Features (v1.1.0)

- In-app WebView browser with a search/URL bar
- Downloads screen (lists files downloaded through the browser)
- Proxy screen (SOCKS5/HTTP profiles, test ping, apply to the WebView)
- Bookmarks (tap the star next to GO) and History (from the ☰ menu)
- Ad/tracker block toggle (blocks a small list of known ad-network domains)
- Dark mode for web pages (forces a dark theme on sites that support it)
- Search engine chooser (Google / Bing / DuckDuckGo) in Profile
- Decorative START/OFF toggle (no automation behind it, purely visual)

## Folder structure you need in your repo

```
your-repo/
├── main.py
├── buildozer.spec
├── assets/
│   ├── home_bg.jpg      <- your wallpaper image
│   └── logo.png         <- your logo image
└── .github/
    └── workflows/
        └── build.yml
```

`main.py`, `buildozer.spec` and `.github/workflows/build.yml` are already
here. You just need to add your own `assets/home_bg.jpg` and
`assets/logo.png` next to `main.py` before pushing.

## How to build the APK with GitHub Actions (no local setup needed)

1. Create a new GitHub repository (or use an existing one).
2. Copy all the files above into it, keeping the same folder structure.
3. Add your `assets/home_bg.jpg` and `assets/logo.png`.
4. Commit and push to the `main` branch:
   ```
   git add .
   git commit -m "Add Apex Creator Browser"
   git push origin main
   ```
5. On GitHub, open your repo -> the **Actions** tab. You'll see a workflow
   run called "Build APK" start automatically (it also runs if you push
   again later, or you can click **Run workflow** to trigger it manually).
6. Wait for it to finish (first run takes around 20-30 minutes because it
   downloads the Android SDK/NDK; later runs are faster thanks to caching).
7. When it finishes with a green check, open that run and scroll down to
   **Artifacts**. Download `apex-creator-browser-apk` — it's a zip
   containing your `.apk` file.
8. Transfer the APK to your phone and install it (you may need to allow
   "install unknown apps" for whichever app you use to open it).

## If the build fails

Open the failed run in the **Actions** tab and look at the red step — the
log tells you exactly what went wrong. The most common causes:

- **Missing assets**: if `assets/home_bg.jpg` or `assets/logo.png` aren't in
  the repo, the app still builds fine (the code falls back to a blank
  background/placeholder text), so this won't break the build.
- **androidx.webkit dependency fails to resolve**: this only affects the
  WebView proxy feature. You can remove the line
  `android.gradle_dependencies = androidx.webkit:webkit:1.8.0` from
  `buildozer.spec` and rebuild — everything else in the app still works.
- **Out of cache / first run timeout**: GitHub Actions free runners have a
  6-hour per-job limit, which is normally more than enough; if a run is
  cut off, just re-run it — the SDK/NDK cache from the first attempt will
  speed up the retry.

## Testing on your own computer first (optional)

If you have Linux (or WSL2 on Windows) and want to test before pushing:

```
pip install buildozer cython
buildozer android debug
```

The APK will appear in the `bin/` folder.
