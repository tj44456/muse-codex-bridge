"""Owner-operated local handoffs and guarded Ubuntu calculation receipts.

Importing or opening this window never submits work, opens a browser, changes
controls, sends input to another window, or calls a paid provider.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import queue
import threading

import isolated_packets as packets

BOUNDARIES = (
    "Dot handoffs stay local: this app has no connected Dot session. "
    "Owner-named AI components are software routes, not a verified nonsoftware entity. "
    "Ubuntu calculations use existing controls and do not operate your Windows pointer or keyboard. "
    "The guest still shares this PC's physical resources."
)
STAGES = (
    "Prepared is not sent. Queued is not finished. An observed Ubuntu calculation "
    "is not independent proof of its mathematics, a physical result, training, or Maren's review."
)


def _new_bridge():
    from isolated_bridge import IsolatedBridge
    return IsolatedBridge()


def _read_file(path):
    from isolated_bridge import read_json_file
    return read_json_file(path)


def _write_file(path, value):
    from isolated_bridge import write_new_json
    return write_new_json(path, value)


def receipt_summary(receipt):
    """Validate selected scalars without traversing private or large raw records."""
    def select(source, strings, booleans, *, project_id=False):
        if type(source) is not dict:
            raise ValueError("Receipt summary must be a plain object")
        result = {}
        for key in strings:
            if key in source:
                value = source[key]
                if type(value) is not str or not value or len(value.encode("utf8")) > 512:
                    raise ValueError("Receipt summary field is not a bounded string: " + key)
                result[key] = value
        for key in booleans:
            if key in source:
                if type(source[key]) is not bool:
                    raise ValueError("Receipt summary field is not a boolean: " + key)
                result[key] = source[key]
        if project_id and "project_id" in source:
            value = source["project_id"]
            valid = ((type(value) is int and 0 < value <= 2**63 - 1) or
                     (type(value) is str and 0 < len(value.encode("utf8")) <= 128))
            if not valid:
                raise ValueError("Receipt project identity is invalid")
            result["project_id"] = value
        if "status" not in result:
            raise ValueError("Receipt summary needs an explicit status")
        return result
    result = select(receipt,
        ("status", "stable_key", "packet_sha256"),
        ("delivered", "guest_execution_observed", "physical_application_verified",
         "model_training_performed", "reported_tool_failure", "reviewed_by_maren"),
        project_id=True)
    if "guest_evidence" in receipt:
        result["guest_evidence"] = select(receipt["guest_evidence"],
            ("status", "execution_environment", "science_receipt", "input_sha256", "result_sha256", "error_type"),
            ("independent_mathematics_checked_here", "physical_application_verified", "language_model_used", "reviewed_by_maren"))
    return result


class Controller:
    """Headless local state. Failed actions preserve the previous checked packet."""
    def __init__(self, *, bridge_factory=None, reader=None, writer=None):
        self.participants = packets.catalog()
        self.routes = packets.existing_packets().route_catalog()
        self.task = self.packet = self.receipt = None
        self.status = "Nothing submitted. Load or edit a task, then Prepare."
        self.bridge_factory = bridge_factory or _new_bridge
        self.reader, self.writer = reader or _read_file, writer or _write_file
        self._bridge_instance = None

    def _bridge(self):
        if self._bridge_instance is None:
            self._bridge_instance = self.bridge_factory()
        return self._bridge_instance

    def load_value(self, value):
        value = packets.loads(packets.canonical(value))
        if type(value) is dict and value.get("schema") == packets.SCHEMA:
            packet = packets.verify(value)
            task = packet["base_packet"]["task"]
        else:
            checked = packets.existing_packets().prepare(value, "codex")
            task, packet = checked["task"], None
        self.task, self.packet, self.receipt = task, packet, None
        self.status = "Loaded locally. No task was submitted or sent."
        return task

    def load_file(self, path):
        return self.load_value(self.reader(Path(path)))

    def prepare(self, raw, participant, *, route=None, engine=None, profile=None, model=None):
        if type(raw) is str:
            raw = raw.encode("utf8")
        packet = packets.prepare(packets.loads(raw), participant, route=route,
                                 engine=engine, profile=profile, model=model)
        self.task, self.packet, self.receipt = packet["base_packet"]["task"], packet, None
        self.status = "Prepared locally. Nothing queued, sent, approved, or reviewed."
        return packet

    def _checked(self):
        if self.packet is None:
            raise ValueError("Prepare or load a checked packet first")
        return packets.verify(self.packet)

    def save(self, path):
        result = self.writer(Path(path), self._checked())
        self.status = "Saved a new local packet. No work was submitted."
        return result

    def action(self, name):
        if name not in {"submit", "inspect"}:
            raise ValueError("Only explicit queue and receipt inspection are supported")
        packet = self._checked()
        if name == "submit" and packet["execution"]["local_queue_eligible"] is not True:
            raise ValueError("This selection is a prepared handoff only; it has no guest calculator dispatch")
        result = getattr(self._bridge(), name)(packet)
        if type(result) is not dict:
            raise ValueError("No valid receipt returned; inspect existing work before doing anything else")
        # Do not traverse/copy the full private row or report: legitimate retained
        # evidence can exceed packet bounds. Validate only the displayed scalars.
        # Input packets keep their existing independent size/depth restrictions.
        result = packets.loads(packets.canonical(receipt_summary(result)))
        self.receipt = result
        self.status = ("Queue reply received; inspect its actual status. No retry was made."
                       if name == "submit" else "Saved receipt inspected. No work was replayed.")
        return result

    def display(self):
        text = self.status + "\n\n" + STAGES
        if self.packet is not None:
            text += "\n\n" + packets.render_text(self.packet)
        if self.receipt is not None:
            text += "\n\nLOCAL RECEIPT SUMMARY\n" + json.dumps(
                receipt_summary(self.receipt), ensure_ascii=False, indent=2, allow_nan=False)
            text += "\nFull source and calculation records remain in the existing private local store."
        return text + "\n\n" + BOUNDARIES


def sample_task():
    return {
        "task_id": "TASK-999", "intent": "Prepare a local task plan for an owned sample check.",
        "action": "planning", "sources": [{"source_id": "sample",
        "reference": "Synthetic local example, not a private source", "sha256": None}],
        "acceptance_tests": ["Distinguish a proposed plan from an observed result."],
    }


def self_check():
    def forbidden():
        raise AssertionError("Headless preparation must not construct a live bridge")
    controller = Controller(bridge_factory=forbidden)
    packet = controller.prepare(packets.canonical(sample_task()), "dot-chatgpt")
    return {"ok": packet["status"] == "prepared" and controller.receipt is None,
            "participant_count": len(controller.participants), "queue_called": False,
            "model_called": False, "external_sent": False,
            "scope": "Headless preparation only; no production queue or visible GUI test."}


class Window:
    """Explicit actions only; an accepted action's thread is never abandoned by Close."""
    def __init__(self, root, controller=None):
        import tkinter as tk
        from tkinter import ttk
        from tkinter.scrolledtext import ScrolledText
        self.root, self.controller = root, controller or Controller()
        self.busy, self.dirty, self.loading = False, True, False
        self.completions = queue.Queue()
        root.title("Isolated Assistant Coordination - Dot and AI Components")
        root.geometry("1060x850")
        root.minsize(780, 650)
        pane = ttk.Frame(root, padding=10)
        pane.pack(fill="both", expand=True)
        ttk.Label(pane, text="Separate tasks and evidence", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(pane, text=BOUNDARIES, wraplength=1000).pack(fill="x", pady=6)
        choices = ttk.Frame(pane)
        choices.pack(fill="x")
        self.participant = tk.StringVar(value="dot-chatgpt")
        self.route = tk.StringVar(value="viewer-openclaw")
        self.engine = tk.StringVar(value="local_ai")
        self.profile = tk.StringVar(value="default")
        self.model = tk.StringVar(value="")
        self.fields = []
        for column, (label, variable, values) in enumerate((
            ("Participant", self.participant, [r["id"] for r in self.controller.participants]),
            ("Concrete route", self.route, [r["id"] for r in self.controller.routes]),
            ("Response engine", self.engine, ()), ("Learning memory", self.profile, ()),
        )):
            ttk.Label(choices, text=label).grid(row=0, column=column, sticky="w", padx=3)
            field = ttk.Combobox(choices, textvariable=variable, values=values, state="readonly", width=23)
            field.grid(row=1, column=column, sticky="ew", padx=3)
            choices.columnconfigure(column, weight=1)
            self.fields.append(field)
        modelrow = ttk.Frame(pane)
        modelrow.pack(fill="x", pady=5)
        ttk.Label(modelrow, text="Merlin model label (handoff only): ").pack(side="left")
        self.model_field = ttk.Entry(modelrow, textvariable=self.model, width=36)
        self.model_field.pack(side="left")
        self.target = tk.StringVar()
        ttk.Label(pane, textvariable=self.target, wraplength=1000).pack(fill="x", pady=5)
        ttk.Label(pane, text="Task JSON - load a task or prepared packet").pack(anchor="w")
        self.editor = ScrolledText(pane, height=10, wrap="word", undo=True)
        self.editor.pack(fill="both", expand=True)
        self.editor.insert("1.0", json.dumps(sample_task(), indent=2))
        actions = ttk.Frame(pane)
        actions.pack(fill="x", pady=7)
        self.buttons = {}
        for label, command in (("Load task", self.load), ("Prepare", self.prepare),
                ("Save packet", self.save), ("Queue guest calculation", lambda: self.action("submit")),
                ("Inspect receipt", lambda: self.action("inspect"))):
            button = ttk.Button(actions, text=label, command=command)
            button.pack(side="left", padx=(0, 5))
            self.buttons[label] = button
        self.status = tk.StringVar(value=self.controller.status)
        ttk.Label(pane, textvariable=self.status, wraplength=1000).pack(fill="x")
        self.output = ScrolledText(pane, height=16, wrap="word", state="disabled")
        self.output.pack(fill="both", expand=True, pady=5)
        for variable in (self.participant, self.route, self.engine, self.profile, self.model):
            variable.trace_add("write", self.selection)
        self.editor.bind("<<Modified>>", self.edited)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.selection()
        self.show()
        self.poll_id = root.after(100, self.poll)

    def show(self):
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", self.controller.display())
        self.output.configure(state="disabled")
        self.status.set(self.controller.status)

    def update_buttons(self):
        prepared = self.controller.packet is not None and not self.dirty
        for label, button in self.buttons.items():
            ready = not self.busy and (label in {"Load task", "Prepare"} or prepared)
            if label == "Queue guest calculation":
                ready = ready and self.controller.packet["execution"]["local_queue_eligible"] is True
            button.configure(state="normal" if ready else "disabled")

    def selection(self, *_):
        connected = self.participant.get() == "owner-ai-components"
        row = next(r for r in self.controller.routes if r["id"] == self.route.get())
        viewer = connected and self.route.get().startswith("viewer-")
        self.fields[0].configure(state="disabled" if self.busy else "readonly")
        self.fields[1].configure(state="readonly" if connected and not self.busy else "disabled")
        for field, name in ((self.fields[2], "engines"), (self.fields[3], "profiles")):
            field.configure(values=row.get(name, ()), state="readonly" if viewer and not self.busy else "disabled")
        self.model_field.configure(state="normal" if connected and self.route.get().startswith("merlin-") and not self.busy else "disabled")
        self.target.set("Concrete environment: Ubuntu WSL2 for supported Viewer calculator tasks; other selections prepare handoffs only."
                        if connected else "Dot in ChatGPT: no authenticated connection in this helper; local handoff preparation only.")
        if not self.loading:
            self.dirty = True
        self.update_buttons()

    def edited(self, _=None):
        if self.editor.edit_modified():
            if not self.loading:
                self.dirty = True
            self.editor.edit_modified(False)
            self.update_buttons()

    def fail(self, error):
        self.status.set("Action could not be confirmed: " + str(error) + ". Input and previous packet retained. Nothing is automatically retried.")

    def prepare(self):
        if self.busy:
            return
        try:
            options = {}
            if self.participant.get() == "owner-ai-components":
                row = next(r for r in self.controller.routes if r["id"] == self.route.get())
                viewer = self.route.get().startswith("viewer-")
                options = {"route": self.route.get(), "engine": self.engine.get() if viewer else None,
                           "profile": self.profile.get() if viewer else None,
                           "model": self.model.get() if self.route.get().startswith("merlin-") else row.get("model")}
            self.controller.prepare(self.editor.get("1.0", "end-1c"), self.participant.get(), **options)
            self.editor.edit_modified(False)
            self.dirty = False
            self.show()
        except Exception as error:
            self.fail(error)
        self.update_buttons()

    def load(self):
        from tkinter import filedialog
        if self.busy:
            return
        path = filedialog.askopenfilename(title="Load a local task or packet", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            self.controller.load_file(path)
            self.loading = True
            if self.controller.packet is not None:
                packet = self.controller.packet
                selected = packet["base_packet"]["recipient"]
                self.participant.set(packet["participant"]["id"])
                self.route.set(packet["execution"]["route"] or "viewer-openclaw")
                self.engine.set(selected["engine"] or "local_ai")
                self.profile.set(selected["profile"] or "default")
                self.model.set(selected["model"] or "")
            self.editor.delete("1.0", "end")
            self.editor.insert("1.0", json.dumps(self.controller.task, ensure_ascii=False, indent=2))
            self.editor.edit_modified(False)
            self.dirty = self.controller.packet is None
            self.show()
        except Exception as error:
            self.fail(error)
        finally:
            self.loading = False
            self.update_buttons()

    def save(self):
        from tkinter import filedialog
        if self.busy or self.dirty:
            return
        path = filedialog.asksaveasfilename(title="Save a new local packet (no overwrite)", defaultextension=".json", filetypes=[("JSON", "*.json")])
        if path:
            try:
                self.controller.save(path)
                self.show()
            except Exception as error:
                self.fail(error)

    def action(self, name):
        if self.busy or self.dirty:
            return
        self.busy = True
        self.status.set("Waiting for the requested local action. No automatic retry; closing waits for its receipt.")
        self.editor.configure(state="disabled")
        self.loading = True
        self.selection()
        self.loading = False
        def work():
            try:
                self.controller.action(name)
                self.completions.put(None)
            except Exception as error:
                self.completions.put(error)
        threading.Thread(target=work, name="isolated-coordination-action", daemon=False).start()

    def poll(self):
        try:
            error = self.completions.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            self.editor.configure(state="normal")
            self.loading = True
            self.selection()
            self.loading = False
            self.show() if error is None else self.fail(error)
            self.update_buttons()
        self.poll_id = self.root.after(100, self.poll)

    def close(self):
        if self.busy:
            self.status.set("An explicitly requested local action is awaiting its receipt. Wait before closing; it will not be retried.")
            return False
        self.root.after_cancel(self.poll_id)
        self.root.destroy()
        return True


def launch():
    import tkinter as tk
    root = tk.Tk()
    Window(root)
    root.mainloop()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args(argv)
    if args.self_check:
        print(json.dumps(self_check(), sort_keys=True))
    else:
        launch()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
