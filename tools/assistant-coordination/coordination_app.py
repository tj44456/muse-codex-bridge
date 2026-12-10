"""Small owner-operated local coordination window. Import never opens the UI.

Load and Prepare are local reference operations. Queue, inspect and note are
separate explicit buttons; no browser, provider, service or approval controls
are supplied. Hosted handoffs stay local for the existing reviewed workflow.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import queue
import threading

import coordination_packets as packets

HANDOFF = (
    "GitHub handoff: use the assigned task branch and results/TASK-###-result.md. "
    "Review the exact outgoing content for private material before authorized delivery. "
    "Record Maren's review only after her actual reply is observed. This window does "
    "not post to GitHub, Muse, Merlin, email, or any paid service."
)
STAGES = (
    "Prepared = local packet. Queued = accepted local work, not completed work. "
    "A model answer is not an independently verified outcome. Maren review is "
    "unknown unless supported by her actual review record."
)


def _new_bridge():
    from coordination_bridge import LocalBridge
    return LocalBridge()


def _read_file(path):
    from coordination_bridge import read_json_file
    return read_json_file(path)


def _write_file(path, value):
    from coordination_bridge import write_new_json
    return write_new_json(path, value)


class Controller:
    """Headless state controller. An error does not discard the loaded packet."""
    def __init__(self, *, bridge_factory=None, reader=None, writer=None):
        self.routes = packets.route_catalog()
        self.task = None
        self.packet = None
        self.receipt = None
        self.status = "Nothing submitted. Load or enter a task, then Prepare."
        self.bridge_factory = bridge_factory or _new_bridge
        self.reader, self.writer = reader or _read_file, writer or _write_file
        self._bridge_instance = None

    def _bridge(self):
        if self._bridge_instance is None:
            self._bridge_instance = self.bridge_factory()
        return self._bridge_instance

    def load_value(self, value):
        # Bounded clone before use; a raw task is checked using the existing
        # ordinary local preparation route without running that route.
        value = packets.loads(packets.canonical(value))
        if type(value) is dict and value.get("schema") == packets.SCHEMA:
            checked = packets.verify(value)
            task, packet = checked["task"], checked
            status = "Prepared packet loaded locally. Nothing submitted by loading."
        else:
            checked = packets.prepare(value, "viewer-openclaw", engine="local_ai", profile="default")
            task, packet = checked["task"], None
            status = "Task loaded locally. Choose its recipient and Prepare; nothing submitted."
        self.task, self.packet, self.receipt, self.status = task, packet, None, status
        return task

    def load_file(self, path):
        return self.load_value(self.reader(Path(path)))

    def prepare(self, raw, recipient, *, engine=None, profile=None, model=None):
        if type(raw) is str:
            raw = raw.encode("utf8")
        task = packets.loads(raw)
        packet = packets.prepare(task, recipient, engine=engine, profile=profile, model=model)
        self.task, self.packet, self.receipt = packet["task"], packet, None
        self.status = "Prepared locally. Not queued, sent, reviewed, or approved."
        return packet

    def _checked(self):
        if self.packet is None:
            raise ValueError("Prepare or load a checked packet first")
        return packets.verify(self.packet)

    def save(self, path):
        result = self.writer(Path(path), self._checked())
        self.status = "Local packet saved to a new file. Nothing submitted."
        return result

    def action(self, name):
        if name not in {"submit", "inspect", "note"}:
            raise ValueError("Only explicit local queue, receipt check, and local note are available")
        packet = self._checked()
        result = getattr(self._bridge(), name)(packet)
        # Check returned plain JSON before replacing displayed evidence.
        json.dumps(result, ensure_ascii=False, allow_nan=False)
        if type(result) is not dict:
            raise ValueError("Local bridge did not return an object; inspect existing evidence")
        self.receipt = result
        self.status = {
            "submit": "Local queue reply received. Read the receipt for actual acceptance or rejection.",
            "inspect": "Saved receipt checked. No operation was replayed by this window.",
            "note": "Local note reply received. This is reference data, not training or external delivery.",
        }[name]
        return result

    def display(self):
        text = self.status + "\n\n" + STAGES
        if self.packet is not None:
            text += "\n\n" + packets.render_text(self.packet)
        if self.receipt is not None:
            text += "\n\nACTUAL LOCAL BRIDGE REPLY\n" + json.dumps(self.receipt, ensure_ascii=False, indent=2, allow_nan=False)
        return text + "\n\n" + HANDOFF


def sample_task():
    return {"task_id": "TASK-999", "intent": "Prepare a local plan for an owned sample check; do not execute it.",
            "action": "planning", "sources": [{"source_id": "sample", "reference": "Synthetic local example, not a private source", "sha256": None}],
            "acceptance_tests": ["Return a proposed plan and distinguish it from an observed result."]}


def self_check():
    def forbidden():
        raise AssertionError("Self-check must not construct a live bridge")
    controller = Controller(bridge_factory=forbidden)
    packet = controller.prepare(packets.canonical(sample_task()), "viewer-openclaw", engine="local_ai", profile="default")
    return {"ok": packet["status"] == "prepared" and controller.receipt is None,
            "recipient_count": len(controller.routes), "queue_called": False,
            "model_called": False, "external_sent": False,
            "scope": "Headless local preparation only; not a visible GUI or production queue test."}


def launch():
    import tkinter as tk
    from tkinter import filedialog, ttk
    from tkinter.scrolledtext import ScrolledText

    controller = Controller()
    root = tk.Tk()
    root.title("Assistant Coordination — Local Tasks and Evidence")
    root.geometry("1060x860")
    root.minsize(760, 620)
    pane = ttk.Frame(root, padding=10)
    pane.pack(fill="both", expand=True)
    ttk.Label(pane, text="Prepare tasks for your assistants", font=("Segoe UI", 14, "bold")).pack(anchor="w")
    ttk.Label(pane, text=STAGES, wraplength=1000).pack(fill="x", pady=(4, 8))
    choices = ttk.Frame(pane)
    choices.pack(fill="x")
    recipient = tk.StringVar(value="viewer-openclaw")
    engine = tk.StringVar(value="local_ai")
    profile = tk.StringVar(value="default")
    model = tk.StringVar(value="")
    fields = []
    for column, (label, variable, values, width) in enumerate((
        ("Recipient", recipient, [item["id"] for item in controller.routes], 24),
        ("Response engine", engine, (), 21), ("Learning memory", profile, (), 16))):
        ttk.Label(choices, text=label).grid(row=0, column=column, sticky="w", padx=3)
        widget = ttk.Combobox(choices, textvariable=variable, values=values, state="readonly", width=width)
        widget.grid(row=1, column=column, sticky="ew", padx=3)
        fields.append(widget)
    ttk.Label(choices, text="Model (Merlin label only)").grid(row=0, column=3, sticky="w", padx=3)
    model_field = ttk.Entry(choices, textvariable=model, width=30)
    model_field.grid(row=1, column=3, sticky="ew", padx=3)
    choices.columnconfigure(3, weight=1)
    limitation = tk.StringVar()
    ttk.Label(pane, textvariable=limitation, wraplength=1000).pack(fill="x", pady=6)
    ttk.Label(pane, text="Task JSON — load an existing task or edit this synthetic example").pack(anchor="w")
    editor = ScrolledText(pane, height=10, wrap="word", undo=True)
    editor.pack(fill="both", expand=True)
    editor.insert("1.0", json.dumps(sample_task(), ensure_ascii=False, indent=2))
    actions = ttk.Frame(pane)
    actions.pack(fill="x", pady=8)
    status = tk.StringVar(value=controller.status)
    ttk.Label(pane, textvariable=status, wraplength=1000).pack(fill="x")
    output = ScrolledText(pane, height=15, wrap="word", state="disabled")
    output.pack(fill="both", expand=True, pady=(6, 0))
    ttk.Label(pane, text=HANDOFF, wraplength=1000).pack(fill="x", pady=(6, 0))
    state = {"busy": False, "dirty": True, "loading": False}
    completions = queue.Queue()
    buttons = []

    def show():
        output.configure(state="normal")
        output.delete("1.0", "end")
        output.insert("1.0", controller.display())
        output.configure(state="disabled")
        status.set(controller.status)

    def update_buttons():
        for button, requires_packet in buttons:
            ready = not state["busy"] and (not requires_packet or (controller.packet is not None and not state["dirty"]))
            if button.cget("text") == "Queue local" and not recipient.get().startswith(("viewer-", "webui-")):
                ready = False
            button.configure(state="normal" if ready else "disabled")

    def selection(*_):
        row = next(item for item in controller.routes if item["id"] == recipient.get())
        viewer = recipient.get().startswith("viewer-")
        fields[1].configure(values=row.get("engines", ()), state="readonly" if viewer else "disabled")
        fields[2].configure(values=row.get("profiles", ()), state="readonly" if viewer else "disabled")
        model_field.configure(state="normal" if recipient.get().startswith("merlin-") else "disabled")
        limitation.set(row["label"] + ". " + (
            "Local queue respects existing controls. A receipt is needed; no automatic model success is claimed."
            if recipient.get().startswith(("viewer-", "webui-")) else
            "Handoff preparation only here. Hosted model catalogs, training, delivery and Maren review are not verified."))
        if not state["loading"]:
            state["dirty"] = True
        update_buttons()

    def edit_event(_=None):
        if editor.edit_modified():
            if not state["loading"]:
                state["dirty"] = True
            editor.edit_modified(False)
            update_buttons()

    def fail(error):
        status.set("Could not complete this action: " + str(error) + ". Your input and previous packet are retained.")

    def prepare():
        try:
            viewer = recipient.get().startswith("viewer-")
            selected = next(row for row in controller.routes if row["id"] == recipient.get())
            selected_model = (model.get() if recipient.get().startswith("merlin-") else selected.get("model"))
            controller.prepare(editor.get("1.0", "end-1c"), recipient.get(),
                               engine=engine.get() if viewer else None,
                               profile=profile.get() if viewer else None, model=selected_model)
            state["dirty"] = False
            show()
        except Exception as error:
            fail(error)
        update_buttons()

    def load():
        path = filedialog.askopenfilename(title="Load a local task or prepared packet", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            controller.load_file(path)
            state["loading"] = True
            if controller.packet is not None:
                selected = controller.packet["recipient"]
                recipient.set(selected["id"])
                engine.set(selected["engine"] or "local_ai")
                profile.set(selected["profile"] or "default")
                model.set(selected["model"] or "")
            editor.delete("1.0", "end")
            editor.insert("1.0", json.dumps(controller.task, ensure_ascii=False, indent=2))
            editor.edit_modified(False)
            state["dirty"] = controller.packet is None
            show()
        except Exception as error:
            fail(error)
        finally:
            state["loading"] = False
            update_buttons()

    def save():
        path = filedialog.asksaveasfilename(title="Save a new local packet (existing files are never replaced)", defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            controller.save(path)
            show()
        except Exception as error:
            fail(error)

    def local_action(name):
        if state["busy"] or state["dirty"]:
            return
        state["busy"] = True
        status.set("Waiting for the explicit local action. It will not be automatically retried.")
        update_buttons()
        editor.configure(state="disabled")
        for widget in fields + [model_field]:
            widget.configure(state="disabled")
        def work():
            try:
                controller.action(name)
                completions.put(None)
            except Exception as error:
                completions.put(error)
        # Keep this already requested local action alive if a window-close event
        # arrives. Closing is deferred until its bounded reply/error is recorded.
        threading.Thread(target=work, name="local-coordination-action", daemon=False).start()

    def poll():
        try:
            result = completions.get_nowait()
        except queue.Empty:
            pass
        else:
            state["busy"] = False
            editor.configure(state="normal")
            fields[0].configure(state="readonly")
            state["loading"] = True
            selection()
            state["loading"] = False
            show() if result is None else fail(result)
            update_buttons()
        root.after(100, poll)

    for text, command, needed in (
        ("Load task", load, False), ("Prepare", prepare, False), ("Save packet", save, True),
        ("Queue local", lambda: local_action("submit"), True),
        ("Check receipt", lambda: local_action("inspect"), True),
        ("Record local note", lambda: local_action("note"), True)):
        button = ttk.Button(actions, text=text, command=command)
        button.pack(side="left", padx=(0, 5))
        buttons.append((button, needed))
    for variable in (recipient, engine, profile, model):
        variable.trace_add("write", selection)
    editor.bind("<<Modified>>", edit_event)
    def close():
        if state["busy"]:
            status.set("An explicitly requested local action is still waiting. Its state will be retained; wait for its reply before closing.")
        else:
            root.destroy()
    root.protocol("WM_DELETE_WINDOW", close)
    selection()
    show()
    poll()
    root.mainloop()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-check", action="store_true", help="Headless preparation check; no queue, model or GUI launch")
    args = parser.parse_args(argv)
    if args.self_check:
        print(json.dumps(self_check(), sort_keys=True))
        return 0
    launch()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
