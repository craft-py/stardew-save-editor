[app]
title = Stardew Save Editor
package.name = stardeweditor
package.domain = org.nax
source.dir = .
source.include_exts = py,json,jpg
version = 1.0
requirements = python3,kivy
orientation = portrait
android.permissions = MANAGE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.api = 33
android.ndk = 25b
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
