#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
App Usage Analytics Module
Tracks which applications are used locally and browser tab usage patterns.

This module extends activity_tracker.py with detailed analytics about:
- Which local apps are used daily (VSCode, Chrome, etc.)
- Frequency and duration of each app
- Browser tab/URL usage patterns
- Peak usage times
"""

import sqlite3
import time
import threading
import json
from datetime import datetime, timedelta, date
from collections import defaultdict, Counter

class AppAnalytics:
    """Persistent app usage analytics with SQLite backend."""
    
    SCHEMA = """
    CREATE TABLE IF NOT EXISTS app_usage (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        app_name     TEXT NOT NULL,
        process_name TEXT,
        session_start REAL NOT NULL,
        session_end   REAL,
        duration_sec  REAL DEFAULT 0,
        browser_url   TEXT,
        category      TEXT DEFAULT 'neutral',
        created_at    REAL DEFAULT (strftime('%s','now'))
    );
    
    CREATE TABLE IF NOT EXISTS tab_activity (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        browser     TEXT,
        url         TEXT,
        title       TEXT,
        time_spent_sec REAL DEFAULT 0,
        visited_at  REAL NOT NULL,
        created_at  REAL DEFAULT (strftime('%s','now'))
    );
    
    CREATE INDEX IF NOT EXISTS idx_app_usage_date ON app_usage(created_at);
    CREATE INDEX IF NOT EXISTS idx_app_usage_app ON app_usage(app_name);
    CREATE INDEX IF NOT EXISTS idx_tab_activity_date ON tab_activity(created_at);
    """
    
    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.Lock()
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.executescript(self.SCHEMA)
        self.conn.commit()
    
    def record_app_usage(self, app_name, process_name, duration_sec, category="neutral", browser_url=None):
        """Record that an app was used."""
        now = time.time()
        with self._lock:
            self.conn.execute(
                """INSERT INTO app_usage 
                   (app_name, process_name, session_start, session_end, 
                    duration_sec, browser_url, category, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (app_name, process_name, now - duration_sec, now, 
                 duration_sec, browser_url, category, now)
            )
            self.conn.commit()
    
    def record_tab_activity(self, browser, url, title, time_spent_sec):
        """Record browser tab activity."""
        now = time.time()
        with self._lock:
            self.conn.execute(
                """INSERT INTO tab_activity 
                   (browser, url, title, time_spent_sec, visited_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (browser, url, title, time_spent_sec, now, now)
            )
            self.conn.commit()
    
    def get_daily_app_usage(self, days=7):
        """Get app usage summary for the last N days.
        
        Returns:
            dict: {
                "date": [
                    {"app": "VSCode", "duration_min": 120, "sessions": 5, "category": "productive"},
                    ...
                ],
                "totals": {"VSCode": {...}, ...}
            }
        """
        since = (datetime.now() - timedelta(days=days)).timestamp()
        
        with self._lock:
            rows = self.conn.execute(
                """SELECT app_name, duration_sec, category, created_at 
                   FROM app_usage 
                   WHERE created_at >= ? 
                   ORDER BY created_at DESC""",
                (since,)
            ).fetchall()
        
        # Group by date and app
        by_date = defaultdict(lambda: defaultdict(lambda: {"duration": 0, "sessions": 0}))
        totals = defaultdict(lambda: {"duration": 0, "sessions": 0, "category": "neutral"})
        
        for row in rows:
            dt = datetime.fromtimestamp(row["created_at"])
            date_key = dt.strftime("%Y-%m-%d")
            app = row["app_name"]
            
            by_date[date_key][app]["duration"] += row["duration_sec"]
            by_date[date_key][app]["sessions"] += 1
            
            totals[app]["duration"] += row["duration_sec"]
            totals[app]["sessions"] += 1
            totals[app]["category"] = row["category"]
        
        # Format response
        result = {
            "period_days": days,
            "by_date": {},
            "totals": {}
        }
        
        for date_key in sorted(by_date.keys()):
            apps_on_date = []
            for app, stats in by_date[date_key].items():
                apps_on_date.append({
                    "app": app,
                    "duration_minutes": round(stats["duration"] / 60, 1),
                    "duration_seconds": round(stats["duration"], 0),
                    "sessions": stats["sessions"],
                })
            result["by_date"][date_key] = sorted(
                apps_on_date, key=lambda x: x["duration_seconds"], reverse=True
            )
        
        for app, stats in totals.items():
            result["totals"][app] = {
                "duration_minutes": round(stats["duration"] / 60, 1),
                "duration_seconds": round(stats["duration"], 0),
                "sessions": stats["sessions"],
                "category": stats["category"],
            }
        
        result["totals"] = dict(sorted(
            result["totals"].items(), 
            key=lambda x: x[1]["duration_seconds"], 
            reverse=True
        ))
        
        return result
    
    def get_browser_usage(self, days=7):
        """Get browser tab usage summary for the last N days.
        
        Returns:
            dict: {
                "by_domain": {"github.com": {"time_min": 60, "visits": 3}, ...},
                "by_browser": {"Chrome": {...}, ...},
                "top_urls": [{"url": "...", "time_min": 30}, ...]
            }
        """
        since = (datetime.now() - timedelta(days=days)).timestamp()
        
        with self._lock:
            rows = self.conn.execute(
                """SELECT browser, url, title, time_spent_sec 
                   FROM tab_activity 
                   WHERE created_at >= ? 
                   ORDER BY visited_at DESC""",
                (since,)
            ).fetchall()
        
        by_domain = defaultdict(lambda: {"time": 0, "visits": 0})
        by_browser = defaultdict(lambda: {"time": 0, "visits": 0})
        by_url = defaultdict(lambda: {"time": 0, "visits": 0})
        
        for row in rows:
            time_sec = row["time_spent_sec"] or 0
            
            # Extract domain from URL
            url = row["url"] or ""
            try:
                from urllib.parse import urlparse
                domain = urlparse(url).netloc or "unknown"
            except:
                domain = "unknown"
            
            by_domain[domain]["time"] += time_sec
            by_domain[domain]["visits"] += 1
            
            by_browser[row["browser"]]["time"] += time_sec
            by_browser[row["browser"]]["visits"] += 1
            
            by_url[url]["time"] += time_sec
            by_url[url]["visits"] += 1
        
        # Format response
        result = {
            "period_days": days,
            "by_domain": {},
            "by_browser": {},
            "top_urls": []
        }
        
        for domain, stats in sorted(by_domain.items(), 
                                   key=lambda x: x[1]["time"], 
                                   reverse=True):
            result["by_domain"][domain] = {
                "time_minutes": round(stats["time"] / 60, 1),
                "time_seconds": round(stats["time"], 0),
                "visits": stats["visits"],
            }
        
        for browser, stats in sorted(by_browser.items(), 
                                    key=lambda x: x[1]["time"], 
                                    reverse=True):
            result["by_browser"][browser] = {
                "time_minutes": round(stats["time"] / 60, 1),
                "time_seconds": round(stats["time"], 0),
                "visits": stats["visits"],
            }
        
        # Top 20 URLs
        for url in sorted(by_url.keys(), 
                         key=lambda x: by_url[x]["time"], 
                         reverse=True)[:20]:
            if url:
                stats = by_url[url]
                result["top_urls"].append({
                    "url": url,
                    "time_minutes": round(stats["time"] / 60, 1),
                    "time_seconds": round(stats["time"], 0),
                    "visits": stats["visits"],
                })
        
        return result
    
    def get_peak_usage_hours(self, days=7):
        """Get peak usage hours (when you're most active).
        
        Returns:
            dict: {
                "by_hour": {
                    "09": {"duration_min": 120, "app_count": 5},
                    ...
                }
            }
        """
        since = (datetime.now() - timedelta(days=days)).timestamp()
        
        with self._lock:
            rows = self.conn.execute(
                """SELECT created_at, duration_sec 
                   FROM app_usage 
                   WHERE created_at >= ? """,
                (since,)
            ).fetchall()
        
        by_hour = defaultdict(float)
        for row in rows:
            dt = datetime.fromtimestamp(row["created_at"])
            hour = dt.strftime("%H")
            by_hour[hour] += row["duration_sec"]
        
        result = {
            "period_days": days,
            "by_hour": {}
        }
        
        for hour in range(24):
            hour_str = f"{hour:02d}"
            result["by_hour"][hour_str] = {
                "duration_minutes": round(by_hour.get(hour_str, 0) / 60, 1),
                "duration_seconds": round(by_hour.get(hour_str, 0), 0),
            }
        
        return result
    
    def get_productivity_score(self, days=7):
        """Calculate productivity score based on app usage patterns.
        
        Returns:
            dict: {
                "score": 75.5,  # 0-100
                "productive_minutes": 240,
                "distracting_minutes": 30,
                "neutral_minutes": 90,
                "breakdown": {...}
            }
        """
        since = (datetime.now() - timedelta(days=days)).timestamp()
        
        with self._lock:
            rows = self.conn.execute(
                """SELECT category, duration_sec 
                   FROM app_usage 
                   WHERE created_at >= ?""",
                (since,)
            ).fetchall()
        
        by_category = defaultdict(float)
        for row in rows:
            by_category[row["category"]] += row["duration_sec"]
        
        productive = by_category.get("productive", 0)
        distracting = by_category.get("distracting", 0)
        neutral = by_category.get("neutral", 0)
        total = productive + distracting + neutral
        
        # Score = (productive / total) * 60 + (1 - distracting/total) * 40
        if total > 0:
            productivity_ratio = productive / total
            distraction_ratio = distracting / total
            score = (productivity_ratio * 60) + ((1 - distraction_ratio) * 40)
        else:
            score = 0
        
        return {
            "period_days": days,
            "score": round(min(100, max(0, score)), 1),
            "productive_minutes": round(productive / 60, 1),
            "distracting_minutes": round(distracting / 60, 1),
            "neutral_minutes": round(neutral / 60, 1),
            "breakdown": {
                "productive_percent": round((productive / total * 100), 1) if total > 0 else 0,
                "distracting_percent": round((distracting / total * 100), 1) if total > 0 else 0,
                "neutral_percent": round((neutral / total * 100), 1) if total > 0 else 0,
            }
        }
    
    def cleanup_old_data(self, days_to_keep=90):
        """Delete analytics older than N days."""
        cutoff = (datetime.now() - timedelta(days=days_to_keep)).timestamp()
        with self._lock:
            self.conn.execute("DELETE FROM app_usage WHERE created_at < ?", (cutoff,))
            self.conn.execute("DELETE FROM tab_activity WHERE created_at < ?", (cutoff,))
            self.conn.commit()


if __name__ == "__main__":
    # Test usage
    analytics = AppAnalytics("test_analytics.db")
    
    # Add some sample data
    analytics.record_app_usage("VSCode", "code.exe", 3600, "productive", None)
    analytics.record_app_usage("Chrome", "chrome.exe", 1800, "neutral", None)
    analytics.record_app_usage("Discord", "discord.exe", 600, "distracting", None)
    
    analytics.record_tab_activity("Chrome", "https://github.com", "GitHub", 300)
    analytics.record_tab_activity("Chrome", "https://youtube.com", "YouTube", 600)
    
    print("Daily App Usage:")
    print(json.dumps(analytics.get_daily_app_usage(1), indent=2))
    
    print("\nBrowser Usage:")
    print(json.dumps(analytics.get_browser_usage(1), indent=2))
    
    print("\nPeak Hours:")
    print(json.dumps(analytics.get_peak_usage_hours(1), indent=2))
    
    print("\nProductivity Score:")
    print(json.dumps(analytics.get_productivity_score(1), indent=2))
