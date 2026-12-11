[app]
title = Trading AI Analyst
package.name = tradingaianalyst
package.domain = com.laurent
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,ttf,json,txt,md
source.exclude_dirs = tests,backend,.git,.github,bin,.buildozer,__pycache__,docs,dist,.pytest_cache
version = 1.0.0
requirements = python3,kivy==2.3.0,requests,urllib3,idna,chardet,certifi,plyer,pypdf
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,READ_EXTERNAL_STORAGE,READ_MEDIA_IMAGES,CAMERA
android.api = 34
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a
android.allow_backup = False
android.accept_sdk_license = True
android.presplash_color = #0B1220
icon.filename = %(source.dir)s/assets/icon.png
presplash.filename = %(source.dir)s/assets/icon.png
p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 1
