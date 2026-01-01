import random
import re
import threading
import time
import urllib.parse
import tkinter as tk
from tkinter import messagebox, ttk
from pathlib import Path

import requests


SAMPLE_SERVER_DAT_SOURCES = [
    "https://downloads.sourceforge.net/project/emuleplus/Server.met/server.met",
    "https://upd.emule-security.org/server.met",
    "https://sites.google.com/site/ircemulespanish/servidores/server.met",
]


def parse_servers(text: str):
    """
    Extract IP:PORT entries from a server.dat-like file.
    """
    pattern = re.compile(r"(?:\d{1,3}\.){3}\d{1,3}:\d{2,5}")
    return list({match.group(0) for match in pattern.finditer(text)})


class EmuleLiteApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("eMule Lite (no downloads)")
        self.servers = []
        self.kad_connected = False
        self.result_items = []
        self.download_thread = None
        self.download_stop = threading.Event()
        self.download_pause = threading.Event()
        self.current_download_url = None
        self.speed_limit_bytes = None

        self._build_layout()

    def _build_layout(self):
        self.root.geometry("760x520")
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill=tk.BOTH, expand=True)

        header = ttk.Label(
            main,
            text="Lightweight eMule-style client (search only)",
            font=("Segoe UI", 14, "bold"),
        )
        header.pack(anchor=tk.W)

        note = ttk.Label(
            main,
            text="Fetch server.dat from a public URL, connect to KAD (stub), and search KAD/ed2k.\n"
            "Downloads intentionally omitted.",
        )
        note.pack(anchor=tk.W, pady=(0, 8))

        src_frame = ttk.LabelFrame(main, text="Server list (server.dat)")
        src_frame.pack(fill=tk.X, pady=6)

        ttk.Label(src_frame, text="server.dat URL").grid(row=0, column=0, padx=6, pady=6)
        self.server_entry = ttk.Entry(src_frame, width=80)
        self.server_entry.grid(row=0, column=1, padx=6, pady=6, sticky="ew")
        self.server_entry.insert(0, random.choice(SAMPLE_SERVER_DAT_SOURCES))
        src_frame.columnconfigure(1, weight=1)

        self.fetch_btn = ttk.Button(
            src_frame, text="Fetch server.dat", command=self.fetch_server_dat
        )
        self.fetch_btn.grid(row=0, column=2, padx=6, pady=6)

        connect_frame = ttk.Frame(main)
        connect_frame.pack(fill=tk.X, pady=6)

        self.server_status = tk.StringVar(value="Servers: 0 loaded")
        self.kad_status = tk.StringVar(value="KAD: disconnected (stub)")

        ttk.Button(connect_frame, text="Connect servers", command=self.connect_servers).pack(
            side=tk.LEFT, padx=4
        )
        ttk.Button(connect_frame, text="Connect KAD", command=self.toggle_kad).pack(
            side=tk.LEFT, padx=4
        )
        ttk.Label(connect_frame, textvariable=self.server_status).pack(
            side=tk.LEFT, padx=8
        )
        ttk.Label(connect_frame, textvariable=self.kad_status).pack(side=tk.LEFT, padx=8)

        search_frame = ttk.LabelFrame(main, text="Search (no downloads)")
        search_frame.pack(fill=tk.BOTH, expand=True, pady=6)

        ttk.Label(search_frame, text="Query").grid(row=0, column=0, padx=6, pady=6)
        self.query_entry = ttk.Entry(search_frame, width=50)
        self.query_entry.grid(row=0, column=1, padx=6, pady=6, sticky="ew")
        search_frame.columnconfigure(1, weight=1)

        ttk.Label(search_frame, text="Network").grid(row=0, column=2, padx=6, pady=6)
        self.network_var = tk.StringVar(value="kad")
        ttk.Combobox(
            search_frame,
            textvariable=self.network_var,
            values=["kad", "ed2k"],
            state="readonly",
            width=10,
        ).grid(row=0, column=3, padx=6, pady=6)

        ttk.Button(search_frame, text="Search", command=self.search).grid(
            row=0, column=4, padx=6, pady=6
        )

        self.results = tk.StringVar(value=[])
        self.results_list = tk.Listbox(search_frame, listvariable=self.results, height=15)
        self.results_list.grid(
            row=1, column=0, columnspan=5, sticky="nsew", padx=6, pady=(0, 6)
        )
        search_frame.rowconfigure(1, weight=1)

        ttk.Button(
            search_frame,
            text="Download selected (stub)",
            command=self.download_selected,
        ).grid(row=2, column=0, columnspan=5, padx=6, pady=(0, 6), sticky="w")
        ttk.Button(
            search_frame,
            text="Download selected (real URL)",
            command=self.download_selected_real,
        ).grid(row=3, column=0, columnspan=5, padx=6, pady=(0, 6), sticky="w")

        dl_frame = ttk.LabelFrame(main, text="HTTP Download")
        dl_frame.pack(fill=tk.X, pady=6)
        ttk.Label(dl_frame, text="Direct URL").grid(row=0, column=0, padx=6, pady=6)
        self.download_url_entry = ttk.Entry(dl_frame, width=80)
        self.download_url_entry.grid(row=0, column=1, padx=6, pady=6, sticky="ew")
        dl_frame.columnconfigure(1, weight=1)
        ttk.Button(dl_frame, text="Download file", command=self.download_url).grid(
            row=0, column=2, padx=6, pady=6
        )
        ttk.Label(dl_frame, text="Speed limit (KB/s, optional)").grid(
            row=1, column=0, padx=6, pady=6, sticky="w"
        )
        self.speed_limit_entry = ttk.Entry(dl_frame, width=15)
        self.speed_limit_entry.grid(row=1, column=1, padx=6, pady=6, sticky="w")
        ctrl_frame = ttk.Frame(dl_frame)
        ctrl_frame.grid(row=1, column=2, padx=6, pady=6, sticky="e")
        ttk.Button(ctrl_frame, text="Pause", command=self.pause_download).pack(side=tk.LEFT, padx=2)
        ttk.Button(ctrl_frame, text="Resume", command=self.resume_download).pack(side=tk.LEFT, padx=2)
        ttk.Button(ctrl_frame, text="Cancel", command=self.cancel_download).pack(side=tk.LEFT, padx=2)
        self.download_progress = tk.StringVar(value="No active download.")
        ttk.Label(dl_frame, textvariable=self.download_progress).grid(
            row=2, column=0, columnspan=3, padx=6, pady=(0, 6), sticky="w"
        )

        self.status = tk.StringVar(value="Ready.")
        ttk.Label(main, textvariable=self.status, foreground="#555").pack(anchor=tk.W)

    def fetch_server_dat(self):
        url = self.server_entry.get().strip()
        if not url:
            messagebox.showwarning("Missing URL", "Please enter a server.dat URL.")
            return

        urls_to_try = [url] + [u for u in SAMPLE_SERVER_DAT_SOURCES if u != url]

        def task():
            errors = []
            for candidate in urls_to_try:
                self._set_status(f"Fetching server.dat from {candidate} ...")
                try:
                    resp = requests.get(candidate, timeout=10)
                    resp.raise_for_status()
                    self.servers = parse_servers(resp.text)
                    self._set_status(
                        f"Loaded {len(self.servers)} servers from server.dat."
                        if self.servers
                        else "No servers found in server.dat."
                    )
                    self.server_status.set(f"Servers: {len(self.servers)} loaded")
                    return
                except requests.HTTPError as exc:
                    status = exc.response.status_code if exc.response is not None else "HTTP error"
                    errors.append(f"{candidate} → {status}")
                except Exception as exc:
                    errors.append(f"{candidate} → {exc}")

            self.servers = []
            self.server_status.set("Servers: 0 loaded")
            summary = "; ".join(errors) if errors else "Unknown error"
            self._set_status(f"Failed to fetch server.dat. Tried: {summary}")
            messagebox.showerror("Fetch failed", f"All sources failed.\n{summary}")

        threading.Thread(target=task, daemon=True).start()

    def download_selected_real(self):
        selection = self.results_list.curselection()
        if not selection:
            messagebox.showinfo("No selection", "Select a search result to download.")
            return
        idx = selection[0]
        if idx >= len(self.result_items):
            messagebox.showerror("No URL", "Selected result has no associated URL.")
            return
        item = self.result_items[idx]
        url = item.get("url")
        if not url:
            messagebox.showerror("No URL", "Selected result has no associated URL.")
            return
        parsed = urllib.parse.urlparse(url)
        filename = Path(parsed.path).name or f"{item.get('name','download')}.bin"
        dest = (Path.home() / "Downloads") / filename
        self._start_download(url, dest)

    def _start_download(self, url: str, dest: Path):
        if self.download_thread and self.download_thread.is_alive():
            messagebox.showinfo("Download busy", "Wait for the current download to finish or cancel it.")
            return

        speed_text = self.speed_limit_entry.get().strip()
        self.speed_limit_bytes = None
        if speed_text:
            try:
                kbps = float(speed_text)
                if kbps > 0:
                    self.speed_limit_bytes = kbps * 1024
            except ValueError:
                messagebox.showwarning("Invalid limit", "Speed limit must be a number (KB/s).")
                return

        dest.parent.mkdir(parents=True, exist_ok=True)
        self.download_stop.clear()
        self.download_pause.clear()
        self.current_download_url = url

        def task():
            self._set_status(f"Downloading {url} -> {dest}")
            self.download_progress.set("Starting download...")
            start_time = time.time()
            bytes_in_window = 0
            window_start = start_time
            try:
                with requests.get(url, stream=True, timeout=15) as resp:
                    resp.raise_for_status()
                    total = int(resp.headers.get("content-length") or 0)
                    downloaded = 0
                    with open(dest, "wb") as fh:
                        for chunk in resp.iter_content(chunk_size=64 * 1024):
                            if self.download_stop.is_set():
                                self._set_status("Download cancelled.")
                                self.download_progress.set("Cancelled.")
                                return
                            while self.download_pause.is_set():
                                self.download_progress.set("Paused.")
                                time.sleep(0.2)
                            if not chunk:
                                continue
                            fh.write(chunk)
                            downloaded += len(chunk)
                            bytes_in_window += len(chunk)
                            now = time.time()
                            if self.speed_limit_bytes:
                                elapsed = now - window_start
                                if elapsed > 0 and bytes_in_window / elapsed > self.speed_limit_bytes:
                                    sleep_time = (bytes_in_window / self.speed_limit_bytes) - elapsed
                                    time.sleep(max(sleep_time, 0))
                                    now = time.time()
                            if now - window_start >= 1:
                                window_start = now
                                bytes_in_window = 0

                            if total:
                                pct = int(downloaded / total * 100)
                                self.download_progress.set(f"{downloaded}/{total} bytes ({pct}%)")
                            else:
                                self.download_progress.set(f"{downloaded} bytes downloaded")
                self._set_status(f"Downloaded to {dest}")
                self.download_progress.set(f"Completed: {dest}")
                messagebox.showinfo("Download complete", f"Saved to:\n{dest}")
            except Exception as exc:
                self._set_status(f"Download failed: {exc}")
                self.download_progress.set("Download failed.")
                messagebox.showerror("Download failed", str(exc))
                if dest.exists():
                    try:
                        dest.unlink()
                    except OSError:
                        pass

        self.download_thread = threading.Thread(target=task, daemon=True)
        self.download_thread.start()

    def pause_download(self):
        if self.download_thread and self.download_thread.is_alive():
            self.download_pause.set()

    def resume_download(self):
        self.download_pause.clear()

    def cancel_download(self):
        if self.download_thread and self.download_thread.is_alive():
            self.download_stop.set()

    def download_url(self):
        url = self.download_url_entry.get().strip()
        if not url:
            messagebox.showwarning("Missing URL", "Enter an HTTP/HTTPS URL to download.")
            return
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https"):
            messagebox.showwarning("Invalid URL", "Only http/https URLs are supported.")
            return

        downloads_dir = Path.home() / "Downloads"
        downloads_dir.mkdir(parents=True, exist_ok=True)
        filename = Path(parsed.path).name or "download.bin"
        dest = downloads_dir / filename
        self._start_download(url, dest)

    def connect_servers(self):
        if not self.servers:
            messagebox.showinfo("No servers", "Fetch server.dat first.")
            return
        sample = ", ".join(self.servers[:3])
        self._set_status(f"Simulated connection to servers: {sample}")

    def download_selected(self):
        """
        Stub download: simulates progress and keeps the app in 'no real downloads' mode.
        """
        selection = self.results_list.curselection()
        if not selection:
            messagebox.showinfo("No selection", "Select a search result to download.")
            return

        item = self.results_list.get(selection[0])
        self._set_status(f"Starting simulated download for: {item}")

        def task():
            for step in range(1, 6):
                time.sleep(0.3)
                self._set_status(f"Downloading (simulated) {item} — {step*20}%")
            self._set_status(f"Finished simulated download: {item}")
            messagebox.showinfo("Download complete", f"Finished simulated download:\n{item}")

        threading.Thread(target=task, daemon=True).start()

    def toggle_kad(self):
        self.kad_connected = not self.kad_connected
        state = "connected" if self.kad_connected else "disconnected"
        self.kad_status.set(f"KAD: {state} (stub)")
        self._set_status(f"KAD {state}.")

    def search(self):
        query = self.query_entry.get().strip()
        if not query:
            messagebox.showwarning("Missing query", "Enter a search term.")
            return
        network = self.network_var.get()
        self._set_status(f"Searching {network.upper()} for '{query}' ...")
        threading.Thread(target=self._do_search, args=(network, query), daemon=True).start()

    def _do_search(self, network: str, query: str):
        # Stubbed search results with example downloadable URLs
        random.seed(hash(query + network))
        base_urls = [
            "https://speed.hetzner.de/10MB.bin",
            "https://speed.hetzner.de/100MB.bin",
            "https://speed.hetzner.de/1GB.bin",
            "https://ipv4.download.thinkbroadband.com/20MB.zip",
            "https://ipv4.download.thinkbroadband.com/100MB.zip",
        ]
        items = []
        display = []
        for i in range(1, 8):
            size_mb = random.randint(1, 700)
            sources = random.randint(1, 50)
            url = base_urls[i % len(base_urls)]
            name = f"{query}-result-{i}"
            items.append({"name": name, "url": url, "network": network, "size_mb": size_mb})
            display.append(
                f"[{network.upper()}] {name} — {size_mb} MB — {sources} sources — URL: {url}"
            )
        self.result_items = items
        self.results.set(display)
        self._set_status(f"Showing {len(display)} stubbed results with URLs for '{query}' on {network.upper()}.")

    def _set_status(self, text: str):
        self.status.set(text)


def main():
    root = tk.Tk()
    EmuleLiteApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
