from __future__ import annotations

import json
import queue
import threading
import urllib.error
import urllib.request
import tkinter as tk

import customtkinter as ctk

GOOGLE_OAUTH_CLIENT_ID = (
    "1098872107510-7qe7qd6sk59fuhe69esg62ke3sh7b0gg.apps.googleusercontent.com"
)
OLLAMA_URL = "http://127.0.0.1:11434"


class AssistantPanel(ctk.CTkFrame):
    """Local Ollama chat and network status panel."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.events: queue.Queue = queue.Queue()
        self.history = []
        self.busy = False
        self.internet_online = None
        self.animation_step = 0
        self.animation_items = []
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        header = ctk.CTkFrame(self, corner_radius=16)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            header, text=app.t("assistant_title"),
            font=ctk.CTkFont(size=25, weight="bold"), anchor="w"
        ).grid(row=0, column=0, padx=20, pady=(16, 4), sticky="ew")
        ctk.CTkLabel(
            header, text=app.t("assistant_intro"), justify="left",
            anchor="w", wraplength=760, text_color=("#52637b", "#b2c2da")
        ).grid(row=1, column=0, padx=20, pady=(0, 16), sticky="ew")

        settings = ctk.CTkFrame(self, corner_radius=12)
        settings.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        settings.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(settings, text=app.t("assistant_model")).grid(
            row=0, column=0, padx=(14, 8), pady=12, sticky="w"
        )
        self.model = ctk.CTkEntry(settings, width=180)
        self.model.insert(0, "llama3.2")
        self.model.grid(row=0, column=1, padx=8, pady=12, sticky="ew")
        self.connection_label = ctk.CTkLabel(
            settings, text=app.t("assistant_ollama_checking"),
            text_color=("#52637b", "#b2c2da")
        )
        self.connection_label.grid(row=0, column=2, padx=14, pady=12)

        self.network = ctk.CTkFrame(self, corner_radius=12)
        self.network.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        self.network.grid_columnconfigure(0, weight=1)
        self.network_label = ctk.CTkLabel(
            self.network, text=app.t("assistant_internet_checking"), anchor="w"
        )
        self.network_label.grid(row=0, column=0, padx=14, pady=(10, 4), sticky="ew")
        self.offline_canvas = tk.Canvas(
            self.network, height=170, highlightthickness=0,
            background="#111827"
        )
        self.offline_canvas.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="ew")
        self.offline_canvas.grid_remove()
        self._draw_robot()

        chat = ctk.CTkFrame(self, corner_radius=12)
        chat.grid(row=3, column=0, sticky="nsew")
        chat.grid_columnconfigure(0, weight=1)
        chat.grid_rowconfigure(0, weight=1)
        self.transcript = ctk.CTkTextbox(
            chat, wrap="word", font=ctk.CTkFont(size=13)
        )
        self.transcript.grid(row=0, column=0, columnspan=2, padx=12, pady=12, sticky="nsew")
        self.transcript.insert("end", app.t("assistant_welcome") + "\n")
        self.transcript.configure(state="disabled")
        self.prompt = ctk.CTkEntry(
            chat, placeholder_text=app.t("assistant_placeholder")
        )
        self.prompt.grid(row=1, column=0, padx=(12, 8), pady=(0, 12), sticky="ew")
        self.prompt.bind("<Return>", self._send_event)
        self.send_button = ctk.CTkButton(
            chat, text=app.t("assistant_send"), command=self.send
        )
        self.send_button.grid(row=1, column=1, padx=(0, 12), pady=(0, 12))

        accounts = ctk.CTkFrame(self, corner_radius=12)
        accounts.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        accounts.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            accounts, text=app.t("assistant_google_configured"),
            anchor="w"
        ).grid(row=0, column=0, padx=14, pady=(10, 2), sticky="ew")
        ctk.CTkLabel(
            accounts, text=app.t("assistant_github_pending"),
            anchor="w"
        ).grid(row=1, column=0, padx=14, pady=2, sticky="ew")
        ctk.CTkLabel(
            accounts, text=app.t("assistant_oauth_note"),
            anchor="w", justify="left", wraplength=760,
            text_color=("#52637b", "#b2c2da")
        ).grid(row=2, column=0, padx=14, pady=(2, 10), sticky="ew")

        self._check_connections()
        self.after(150, self._drain_events)
        self.after(1000, self._animate_robot)

    def _draw_robot(self):
        canvas = self.offline_canvas
        canvas.delete("all")
        canvas.configure(width=500)
        canvas.create_text(
            250, 18, text=self.app.t("assistant_offline_title"),
            fill="#fca5a5", font=("Segoe UI", 12, "bold")
        )
        self.robot_parts = [
            canvas.create_oval(214, 48, 286, 112, fill="#93c5fd", outline="#dbeafe", width=3),
            canvas.create_rectangle(222, 112, 278, 150, fill="#64748b", outline="#cbd5e1", width=2),
            canvas.create_oval(230, 72, 242, 84, fill="#0f172a", outline=""),
            canvas.create_oval(258, 72, 270, 84, fill="#0f172a", outline=""),
            canvas.create_line(250, 48, 250, 36, fill="#93c5fd", width=4),
            canvas.create_oval(244, 28, 256, 40, fill="#f87171", outline="")
        ]
        self.robot_sparks = [
            canvas.create_oval(190, 86, 198, 94, fill="#f87171", outline=""),
            canvas.create_oval(300, 110, 308, 118, fill="#fbbf24", outline=""),
            canvas.create_oval(204, 140, 212, 148, fill="#fbbf24", outline="")
        ]
        canvas.create_text(
            250, 160, text=self.app.t("assistant_offline_caption"),
            fill="#cbd5e1", font=("Segoe UI", 10)
        )

    def _animate_robot(self):
        if not self.winfo_exists():
            return
        if self.internet_online is False:
            self.animation_step = (self.animation_step + 1) % 24
            step = self.animation_step
            shake = -2 if step % 2 else 2
            spread = max(0, step - 10)
            self.offline_canvas.coords(self.robot_parts[0], 214 + shake, 48 - spread,
                                       286 + shake, 112 - spread)
            self.offline_canvas.coords(self.robot_parts[1], 222 + shake, 112 + spread,
                                       278 + shake, 150 + spread)
            self.offline_canvas.coords(self.robot_parts[2], 230 + shake - spread, 72 - spread,
                                       242 + shake - spread, 84 - spread)
            self.offline_canvas.coords(self.robot_parts[3], 258 + shake + spread, 72 - spread,
                                       270 + shake + spread, 84 - spread)
            self.offline_canvas.coords(self.robot_parts[4], 250 + shake, 48 - spread,
                                       250 + shake, 36 - spread)
            self.offline_canvas.coords(self.robot_parts[5], 244 + shake, 28 - spread,
                                       256 + shake, 40 - spread)
            self.offline_canvas.coords(self.robot_sparks[0], 190 - spread, 86 - spread,
                                       198 - spread, 94 - spread)
            self.offline_canvas.coords(self.robot_sparks[1], 300 + spread, 110 + spread,
                                       308 + spread, 118 + spread)
            self.offline_canvas.coords(self.robot_sparks[2], 204 - spread, 140 + spread,
                                       212 - spread, 148 + spread)
            self.offline_canvas.itemconfigure(
                self.robot_parts[0], fill="#475569" if step >= 12 else "#93c5fd"
            )
        self.after(180, self._animate_robot)

    def _check_connections(self):
        def worker():
            online = False
            try:
                request = urllib.request.Request(
                    "https://clients3.google.com/generate_204", method="HEAD",
                    headers={"User-Agent": "OpenCore-Helper/3"}
                )
                with urllib.request.urlopen(request, timeout=3):
                    online = True
            except (OSError, urllib.error.URLError, TimeoutError):
                online = False
            self.events.put(("internet", online))

            try:
                request = urllib.request.Request(OLLAMA_URL + "/api/tags")
                with urllib.request.urlopen(request, timeout=2) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                self.events.put(("ollama", payload.get("models", [])))
            except (OSError, urllib.error.URLError, TimeoutError, ValueError):
                self.events.put(("ollama", None))

        threading.Thread(target=worker, daemon=True, name="ChimpiConnectionCheck").start()
        self.after(30000, self._check_connections)

    def _drain_events(self):
        if not self.winfo_exists():
            return
        try:
            while True:
                event, value = self.events.get_nowait()
                if event == "internet":
                    self.internet_online = value
                    if value:
                        self.network_label.configure(text=self.app.t("assistant_online"))
                        self.offline_canvas.grid_remove()
                    else:
                        self.network_label.configure(text=self.app.t("assistant_offline"))
                        self.offline_canvas.grid()
                elif event in ("answer", "chat_error"):
                    self._handle_chat_result(event, value)
                elif event == "ollama":
                    if value is None:
                        self.connection_label.configure(
                            text=self.app.t("assistant_ollama_missing"),
                            text_color=("#b91c1c", "#fca5a5")
                        )
                    else:
                        self.connection_label.configure(
                            text=self.app.t("assistant_ollama_ready", count=len(value)),
                            text_color=("#15803d", "#86efac")
                        )
        except queue.Empty:
            pass
        self.after(150, self._drain_events)

    def _send_event(self, _event):
        self.send()
        return "break"

    def _append(self, speaker, message):
        self.transcript.configure(state="normal")
        self.transcript.insert("end", f"\n{speaker}\n{message}\n")
        self.transcript.see("end")
        self.transcript.configure(state="disabled")

    def send(self):
        prompt = self.prompt.get().strip()
        model = self.model.get().strip()
        if not prompt or self.busy:
            return
        if not model:
            self._append(self.app.t("assistant_system"), self.app.t("assistant_model_required"))
            return
        self.prompt.delete(0, "end")
        self._append(self.app.t("assistant_you"), prompt)
        self.history.append({"role": "user", "content": prompt})
        self.busy = True
        self.send_button.configure(state="disabled")
        self.connection_label.configure(text=self.app.t("assistant_thinking"))

        def worker():
            try:
                messages = [
                    {
                        "role": "system",
                        "content": self.app.t("assistant_system_prompt")
                    },
                    *self.history[-20:]
                ]
                body = json.dumps({
                    "model": model, "messages": messages, "stream": False
                }).encode("utf-8")
                request = urllib.request.Request(
                    OLLAMA_URL + "/api/chat", data=body,
                    headers={"Content-Type": "application/json"}, method="POST"
                )
                with urllib.request.urlopen(request, timeout=120) as response:
                    result = json.loads(response.read().decode("utf-8"))
                answer = result.get("message", {}).get("content", "").strip()
                if not answer:
                    raise RuntimeError("Ollama returned an empty response")
                self.history.append({"role": "assistant", "content": answer})
                self.events.put(("answer", answer))
            except (OSError, urllib.error.URLError, TimeoutError, ValueError, RuntimeError) as error:
                self.events.put(("chat_error", str(error)))

        threading.Thread(target=worker, daemon=True, name="ChimpiOllamaChat").start()

    def _handle_chat_result(self, event, value):
        self.busy = False
        self.send_button.configure(state="normal")
        if event == "answer":
            self._append(self.app.t("assistant_ai"), value)
        else:
            self._append(
                self.app.t("assistant_system"),
                self.app.t("assistant_chat_error", detail=value)
            )
