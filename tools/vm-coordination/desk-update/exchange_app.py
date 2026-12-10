"""A small local desk for persistent standing permission and shared receipts."""
from __future__ import annotations
import json
import queue
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog
from tkinter.scrolledtext import ScrolledText
from exchange_cli import components, read_json


class Window:
    def __init__(self, root):
        self.root = root
        self.board, self.routes = components()
        self.events = queue.Queue()
        self.busy = False
        self.active = 0
        self.packet_path = tk.StringVar()
        self.sender = tk.StringVar(value='ty')
        self.task = tk.StringVar(value='TASK-012')
        self.key = tk.StringVar()
        self.parent = tk.StringVar()
        root.title('Mutual Assistant Coordination')
        root.geometry('980x740')
        pane = ttk.Frame(root, padding=12); pane.pack(fill='both', expand=True)
        ttk.Label(pane, text='Shared tasks and replies', font=('Segoe UI', 15, 'bold')).pack(anchor='w')
        ttk.Label(pane, text='Routine supported local work uses your saved standing permission. '
            'External connections and provider requirements are shown separately. '
            'Source documents stay unchanged.', wraplength=920).pack(fill='x', pady=7)
        buttons = ttk.Frame(pane); buttons.pack(fill='x')
        for label, action in [('Refresh', self.refresh), ('Pause new work', lambda: self.action('pause')),
                ('Resume', lambda: self.action('resume')), ('Inspect and process', self.tick),
                ('VM and model resources', self.resources)]:
            ttk.Button(buttons, text=label, command=action).pack(side='left', padx=3)
        form = ttk.LabelFrame(pane, text='Submit a prepared task', padding=6); form.pack(fill='x', pady=8)
        for row, (label, variable) in enumerate([('Sender label', self.sender), ('Task ID', self.task),
                ('Stable request key', self.key), ('Parent exchange ID (optional)', self.parent),
                ('Prepared packet JSON', self.packet_path)]):
            ttk.Label(form, text=label).grid(row=row,column=0,sticky='w')
            ttk.Entry(form,textvariable=variable,width=85).grid(row=row,column=1,sticky='ew',padx=6)
        form.columnconfigure(1,weight=1)
        ttk.Button(form,text='Choose packet',command=self.choose).grid(row=4,column=2)
        ttk.Button(form,text='Submit under standing permission',command=self.submit).grid(row=5,column=1,sticky='w',pady=5)
        self.output = ScrolledText(pane,wrap='word',font=('Consolas',10)); self.output.pack(fill='both',expand=True)
        ttk.Label(pane,text='Closing this desk leaves the scheduled worker operating. Pause stops new board dispatch; accepted downstream work retains its own controls.',wraplength=920).pack(fill='x',pady=6)
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.after(100,self.poll)
        self.refresh()

    def background(self, fn, *, control=False):
        if self.busy and not control:
            return
        self.active += 1
        self.busy=True
        def work():
            try: self.events.put(fn())
            except Exception as error: self.events.put({'error':str(error),'type':type(error).__name__})
        threading.Thread(target=work,daemon=False).start()

    def poll(self):
        try:
            value=self.events.get_nowait(); self.active-=1; self.busy=self.active>0
            self.output.delete('1.0','end'); self.output.insert('1.0',json.dumps(value,ensure_ascii=False,indent=2))
        except queue.Empty: pass
        self.root.after(100,self.poll)

    def refresh(self):
        def read():
            rows=self.board.list(limit=12)
            return {'status':self.board.status(),'recent_exchanges':[
                {k:row[k] for k in ('id','task_id','sender','recipient','parent_id','state')}
                for row in rows],'routes':self.routes.catalog()}
        self.background(read)

    def resources(self):
        from vm_view import read_vm_resources
        self.background(lambda:read_vm_resources(compact=True))

    def action(self,name):
        # Pause is admitted even while a slow receipt inspection is running.
        self.background(lambda:getattr(self.board,name)(), control=name=='pause')

    def tick(self):
        self.background(lambda:{'inspection':self.board.inspect(self.routes),'dispatch':self.board.tick(self.routes)})

    def choose(self):
        path=filedialog.askopenfilename(title='Select a prepared packet',filetypes=[('JSON','*.json')])
        if path: self.packet_path.set(path)

    def submit(self):
        task,key,sender,path,parent=(v.get().strip() for v in (self.task,self.key,self.sender,self.packet_path,self.parent))
        self.background(lambda:self.board.propose(task,key,sender,read_json(Path(path)),parent_id=parent or None))

    def close(self):
        if self.busy:
            self.root.after(250,self.close)
        else: self.root.destroy()


if __name__ == '__main__':
    root=tk.Tk(); Window(root); root.mainloop()
