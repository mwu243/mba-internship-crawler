#!/usr/bin/env python3
"""macOS menu bar app for MBA Internship Crawler (PyObjC native)."""

import sys
import os
import webbrowser
import threading
import subprocess
import fcntl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# ========== SINGLE INSTANCE ENFORCEMENT ==========
LOCK_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", ".menubar.lock")

def ensure_single_instance():
    """Ensure only one instance of the menubar app runs at a time."""
    lock_dir = os.path.dirname(LOCK_FILE)
    os.makedirs(lock_dir, exist_ok=True)

    # Use os.open for atomic creation with secure permissions
    try:
        fd = os.open(LOCK_FILE, os.O_CREAT | os.O_WRONLY, 0o600)
        lock_fd = os.fdopen(fd, 'w')
    except OSError:
        sys.exit(1)

    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Don't write PID (information disclosure risk)
        lock_fd.flush()
        return lock_fd  # Keep file open to hold lock
    except (BlockingIOError, IOError):
        # Silent exit - don't leak info about lock file location
        sys.exit(0)

# Acquire lock immediately on import
_lock_handle = ensure_single_instance()

import AppKit
import objc
from Foundation import NSObject, NSPoint
from PyObjCTools import AppHelper

from core.config_loader import load_config
from core.database import Database

CONFIG = load_config()
DB = Database(CONFIG["database"]["path"])

LOCATION_LABELS = {
    "remote": "Remote",
    "nyc": "NYC",
    "sf_bay": "SF/Bay",
    "boston": "Boston",
    "la": "LA",
    "other": "Other",
}

INDUSTRY_LABELS = {
    "vc": "VC",
    "corporate_vc": "Corp VC",
    "pm": "PM",
    "other": "Other",
}

JOB_TYPE_LABELS = {
    "internship": "Intern",
    "fellowship": "Fellow",
    "full_time": "FT",
    "unknown": "Other",
}

MAX_MENU_JOBS = 25
SPIN_FRAMES = ["\u29bf", "\u25e0", "\u25e1", "\u25e0", "\u29bf", "\u25e1"]


def send_notification(title, message):
    notification = AppKit.NSUserNotification.alloc().init()
    notification.setTitle_("MBA Internship Crawler")
    notification.setSubtitle_(title)
    notification.setInformativeText_(message)
    center = AppKit.NSUserNotificationCenter.defaultUserNotificationCenter()
    center.deliverNotification_(notification)


class MBAMenuBarApp(NSObject):
    statusItem = None
    _crawling = False
    _spin_idx = 0
    _spin_timer = None
    _reopen_menu = False
    _menu_is_open = False

    def applicationDidFinishLaunching_(self, notification):
        pass

    # --- Menu Delegate ---
    def menuWillOpen_(self, menu):
        self._menu_is_open = True

    def menuDidClose_(self, menu):
        self._menu_is_open = False
        # If we need to reopen (after filter toggle), do it after a tiny delay
        if self._reopen_menu:
            self._reopen_menu = False
            self.performSelector_withObject_afterDelay_(
                objc.selector(self._popMenu, signature=b"v@:"), None, 0.05
            )

    def _popMenu(self):
        """Programmatically pop open the menu."""
        if self.statusItem and self.statusItem.button():
            btn = self.statusItem.button()
            menu = self.statusItem.menu()
            if menu:
                # Pop menu at the status item button location
                menu.popUpMenuPositioningItem_atLocation_inView_(
                    None, NSPoint(0, 0), btn
                )

    # --- Menu building ---
    def _build_menu(self):
        jobs = self._get_filtered_jobs()
        new_count = sum(1 for j in jobs if j["alerted"] == 0)
        total = DB.get_job_count()

        # Set title
        if self._crawling:
            pass  # Don't change title during crawl (spinner handles it)
        elif new_count > 0:
            self.statusItem.setTitle_(f"MBA Jobs ({new_count})")
        else:
            self.statusItem.setTitle_("MBA Jobs")

        menu = AppKit.NSMenu.new()
        menu.setDelegate_(self)
        menu.setAutoenablesItems_(False)

        # ========== FILTERS AT TOP ==========
        # Location filter row
        loc_header = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "Location:", None, ""
        )
        loc_header.setEnabled_(False)
        menu.addItem_(loc_header)

        self._add_inline_filters(menu, LOCATION_LABELS, self.active_locations, "loc")
        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        # Industry filter row
        ind_header = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "Industry:", None, ""
        )
        ind_header.setEnabled_(False)
        menu.addItem_(ind_header)

        self._add_inline_filters(menu, INDUSTRY_LABELS, self.active_industries, "ind")
        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        # Job Type filter row
        jt_header = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "Type:", None, ""
        )
        jt_header.setEnabled_(False)
        menu.addItem_(jt_header)

        self._add_inline_filters(menu, JOB_TYPE_LABELS, self.active_job_types, "jt")
        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        # ========== STATS ==========
        stats = f"{len(jobs)} shown / {total} total | {new_count} new"
        stats_item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            stats, None, ""
        )
        stats_item.setEnabled_(False)
        menu.addItem_(stats_item)

        last_crawl = DB.get_last_crawl()
        if last_crawl and last_crawl.get("finished_at"):
            ts = last_crawl["finished_at"][:16].replace("T", " ")
            crawl_item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                f"Last crawl: {ts} UTC", None, ""
            )
            crawl_item.setEnabled_(False)
            menu.addItem_(crawl_item)

        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        # ========== JOBS LIST ==========
        if not jobs:
            no_jobs = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                "No jobs match filters", None, ""
            )
            no_jobs.setEnabled_(False)
            menu.addItem_(no_jobs)
        else:
            for j in jobs[:MAX_MENU_JOBS]:
                tag = "\u2605 " if j["alerted"] == 0 else ""  # Star for new
                title = j['title'][:40]
                company = (j["company"] or "Unknown")[:20]
                loc = LOCATION_LABELS.get(j["location_tag"], "")

                label = f"{tag}{title}"
                item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                    label, objc.selector(self.openURL_, signature=b"v@:@"), ""
                )
                item.setRepresentedObject_(j["url"])
                item.setTarget_(self)
                menu.addItem_(item)

                # Subtitle with company and location
                subtitle = f"    {company} \u2022 {loc}"
                sub_item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                    subtitle, objc.selector(self.openURL_, signature=b"v@:@"), ""
                )
                sub_item.setRepresentedObject_(j["url"])
                sub_item.setTarget_(self)
                menu.addItem_(sub_item)

            if len(jobs) > MAX_MENU_JOBS:
                menu.addItem_(AppKit.NSMenuItem.separatorItem())
                more = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                    f"... {len(jobs) - MAX_MENU_JOBS} more \u2192 Open Dashboard",
                    objc.selector(self.openDashboard_, signature=b"v@:@"), ""
                )
                more.setTarget_(self)
                menu.addItem_(more)

        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        # ========== ACTIONS ==========
        crawl_title = "Crawling..." if self._crawling else "Crawl Now"
        crawl = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            crawl_title, objc.selector(self.crawlNow_, signature=b"v@:@"), ""
        )
        crawl.setTarget_(self)
        crawl.setEnabled_(not self._crawling)
        menu.addItem_(crawl)

        dash = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "Open Dashboard", objc.selector(self.openDashboard_, signature=b"v@:@"), ""
        )
        dash.setTarget_(self)
        menu.addItem_(dash)

        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        quit_item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "Quit", objc.selector(self.quitApp_, signature=b"v@:@"), ""
        )
        quit_item.setTarget_(self)
        menu.addItem_(quit_item)

        self.statusItem.setMenu_(menu)

    def _add_inline_filters(self, menu, labels, active_set, prefix):
        """Add filter items inline (not as submenu) with checkmarks."""
        for key, label in labels.items():
            is_active = key in active_set
            check = "\u2713 " if is_active else "    "
            item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                f"{check}{label}",
                objc.selector(self.toggleFilterKeepOpen_, signature=b"v@:@"), ""
            )
            item.setRepresentedObject_(f"{prefix}:{key}")
            item.setTarget_(self)
            # Visual indication: bold if active
            if is_active:
                item.setState_(AppKit.NSOnState)
            menu.addItem_(item)

    def _get_filtered_jobs(self):
        filters = {
            "location_tags": list(self.active_locations),
            "industry_tags": list(self.active_industries),
            "job_types": list(self.active_job_types),
        }
        return DB.get_all_jobs(filters)

    def _filter_set_for_prefix(self, prefix):
        if prefix == "loc":
            return self.active_locations, LOCATION_LABELS
        elif prefix == "ind":
            return self.active_industries, INDUSTRY_LABELS
        else:
            return self.active_job_types, JOB_TYPE_LABELS

    # --- Actions ---
    def openURL_(self, sender):
        url = sender.representedObject()
        if url:
            webbrowser.open(url)

    def toggleFilterKeepOpen_(self, sender):
        """Toggle filter and request menu to reopen."""
        parts = sender.representedObject().split(":", 1)
        prefix, key = parts[0], parts[1]
        active, _ = self._filter_set_for_prefix(prefix)
        if key in active:
            active.discard(key)
        else:
            active.add(key)

        # Rebuild menu and request reopen
        self._reopen_menu = True
        self._build_menu()

    def crawlNow_(self, sender):
        if self._crawling:
            return
        self._crawling = True
        self._spin_idx = 0
        self._build_menu()  # Update menu to show "Crawling..."

        # Start spinner
        self._spin_timer = AppKit.NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            0.4, self, objc.selector(self.spinTick_, signature=b"v@:@"), None, True
        )

        send_notification("Crawling started", "Fetching latest jobs...")

        def do_crawl():
            try:
                script = os.path.join(os.path.dirname(__file__), "run_crawler.py")
                subprocess.run(
                    [sys.executable, script],
                    cwd=os.path.dirname(__file__),
                    capture_output=True,
                    timeout=300,
                )
                jobs = self._get_filtered_jobs()
                new_count = sum(1 for j in jobs if j["alerted"] == 0)
                send_notification("Crawl complete", f"Found {new_count} new jobs")
            except Exception as e:
                send_notification("Crawl failed", str(e)[:100])
            self.performSelectorOnMainThread_withObject_waitUntilDone_(
                objc.selector(self.stopCrawl_, signature=b"v@:@"), None, False
            )

        threading.Thread(target=do_crawl, daemon=True).start()

    def stopCrawl_(self, _):
        if self._spin_timer:
            self._spin_timer.invalidate()
            self._spin_timer = None
        self._crawling = False
        self._build_menu()

    def spinTick_(self, timer):
        self._spin_idx = (self._spin_idx + 1) % len(SPIN_FRAMES)
        self.statusItem.setTitle_(f"MBA Jobs {SPIN_FRAMES[self._spin_idx]}")

    def openDashboard_(self, sender):
        def run_streamlit():
            subprocess.Popen(
                [sys.executable, "-m", "streamlit", "run", "app.py",
                 "--server.headless", "true"],
                cwd=os.path.dirname(__file__),
            )
        threading.Thread(target=run_streamlit, daemon=True).start()
        import time
        time.sleep(2)
        webbrowser.open("http://localhost:8501")

    def autoRefresh_(self, timer):
        self._build_menu()

    def quitApp_(self, sender):
        AppKit.NSApplication.sharedApplication().terminate_(self)


if __name__ == "__main__":
    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(1)  # Accessory (menu bar only, no Dock icon)

    delegate = MBAMenuBarApp.alloc().init()
    app.setDelegate_(delegate)

    # Initialize directly (delegate callback not reliably called in all launch contexts)
    delegate.active_locations = set(LOCATION_LABELS.keys())
    delegate.active_industries = set(INDUSTRY_LABELS.keys())
    delegate.active_job_types = {"internship", "fellowship"}

    statusbar = AppKit.NSStatusBar.systemStatusBar()
    delegate.statusItem = statusbar.statusItemWithLength_(
        AppKit.NSVariableStatusItemLength
    )
    delegate.statusItem.setHighlightMode_(True)
    delegate.statusItem.setTitle_("MBA Jobs")

    delegate._build_menu()

    # Auto-refresh every 30 minutes
    delegate._refresh_timer = AppKit.NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
        1800, delegate, objc.selector(delegate.autoRefresh_, signature=b"v@:@"), None, True
    )

    AppHelper.runEventLoop()
