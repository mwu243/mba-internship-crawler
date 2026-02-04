#!/usr/bin/env python3
"""Minimal debug test - does the full menubar.py work?"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

print("Step 1: importing AppKit...", flush=True)
import AppKit
import objc
from PyObjCTools import AppHelper
print("Step 1: OK", flush=True)

print("Step 2: importing project modules...", flush=True)
try:
    from core.config_loader import load_config
    from core.database import Database
    CONFIG = load_config()
    DB = Database(CONFIG["database"]["path"])
    print(f"Step 2: OK - DB path: {CONFIG['database']['path']}", flush=True)
except Exception as e:
    print(f"Step 2: FAILED - {e}", flush=True)
    DB = None

print("Step 3: testing DB query...", flush=True)
try:
    if DB:
        count = DB.get_job_count()
        print(f"Step 3: OK - {count} jobs", flush=True)
    else:
        print("Step 3: SKIPPED (no DB)", flush=True)
except Exception as e:
    print(f"Step 3: FAILED - {e}", flush=True)

class DebugApp(AppKit.NSObject):
    def applicationDidFinishLaunching_(self, notification):
        print("Step 5: applicationDidFinishLaunching_ called!", flush=True)
        statusbar = AppKit.NSStatusBar.systemStatusBar()
        print("Step 6: got statusbar", flush=True)
        self.statusItem = statusbar.statusItemWithLength_(AppKit.NSVariableStatusItemLength)
        print("Step 7: got statusItem", flush=True)
        self.statusItem.setTitle_("DEBUG OK")
        print("Step 8: setTitle_ done", flush=True)

        menu = AppKit.NSMenu.new()
        quit_item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "Quit", objc.selector(self.quitApp_, signature=b"v@:@"), "q"
        )
        quit_item.setTarget_(self)
        menu.addItem_(quit_item)
        self.statusItem.setMenu_(menu)
        print("Step 9: menu set - should be visible now!", flush=True)

    def quitApp_(self, sender):
        AppKit.NSApplication.sharedApplication().terminate_(self)

print("Step 4: creating NSApplication...", flush=True)
app = AppKit.NSApplication.sharedApplication()
app.setActivationPolicy_(1)
delegate = DebugApp.alloc().init()
app.setDelegate_(delegate)
print("Step 4: OK - starting event loop...", flush=True)
AppHelper.runEventLoop()
