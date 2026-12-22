"""Small offline desktop launcher. Jobs use the same CLI as batch processing."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

MODES = ["从照片生成三张图", "使用复核模型出图", "用已有缓存重绘", "编辑后的站点 JSON", "合成示例"]
FORMATS = ["自动检测 DWG 转换器", "要求 DWG 回读成功", "仅 DXF 与 PDF"]


def command(mode, source, target, station, extra="", format_index=0, oda=""):
    name = ("run", "run", "build", "draw", "demo")[mode]
    args = [name]
    if mode != 4:
        if not source:
            raise ValueError("请选择输入。")
        args.append(str(Path(source).expanduser().resolve()))
    if not target:
        raise ValueError("请选择交付目录。")
    args.extend(["--out", str(Path(target).expanduser().resolve())])
    if station and mode != 3:
        args.extend(["--station", station])
    if mode == 1:
        if not extra:
            raise ValueError("请选择模型交付目录。")
        args.extend(["--reviewed", extra])
    if mode == 2 and extra:
        args.extend(["--marks", extra])
    if oda and format_index != 2:
        args.extend(["--oda", oda])
    args.extend(["--dwg", ("auto", "required", "off")[format_index]])
    return args


class Launcher:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk

        self.root = root
        self.bus = queue.Queue()
        self.active = False
        self.child = None
        self.out = None
        self.work = None
        root.title("SiteCAD   |   无线站点 CAD")
        root.geometry("862x683")
        root.minsize(730, 610)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        root.configure(bg="#f4f7f7")
        main = tk.Frame(root, bg="#173848", padx=24, pady=15)
        main.grid(sticky="ew")
        tk.Label(
            main,
            text="SiteCAD    /    无线站点出图",
            font=("Microsoft YaHei", 16, "bold"),
            bg="#173848",
            fg="white",
        ).pack(anchor="w")
        tk.Label(
            main,
            text="站区平面    ·    铁塔分层平面    ·    设备挂载双立面",
            bg="#173848",
            fg="#c1dddb",
            font=("Microsoft YaHei", 10),
        ).pack(anchor="w")
        area = ttk.Frame(root, padding=21)
        area.grid(row=1, column=0, sticky="nsew")
        area.columnconfigure(1, weight=1)
        area.rowconfigure(9, weight=1)
        self.vars = [tk.StringVar() for _ in range(5)]
        self.mode = ttk.Combobox(area, values=MODES, state="readonly", width=33)
        self.mode.current(0)
        self.mode.grid(row=0, column=1, sticky="ew", pady=5, padx=9)
        ttk.Label(area, text="处理方式").grid(row=0, column=0, sticky="w")
        self.rows = []
        for j, label in enumerate(["原片文件夹", "模型目录", "站点名称", "交付目录", "ODA 转换程序"]):
            lbl = ttk.Label(area, text=label, width=18)
            lbl.grid(row=j + 1, column=0, sticky="w")
            e = ttk.Entry(area, textvariable=self.vars[j])
            e.grid(row=j + 1, column=1, padx=9, pady=5, ipady=4, sticky="ew")
            button = ttk.Button(area, text="浏览…", command=lambda n=j: self.browse(n))
            if j != 2:
                button.grid(row=j + 1, column=2)
            self.rows.append((lbl, e, button))
        self.format = ttk.Combobox(area, values=FORMATS, state="readonly")
        self.format.current(0)
        self.format.grid(row=6, column=1, sticky="ew", pady=5, padx=9)
        ttk.Label(area, text="CAD 交付格式").grid(row=6, column=0, sticky="w")
        self.mode.bind("<<ComboboxSelected>>", self.change)
        self.hint = ttk.Label(area, wraplength=720, foreground="#3c5963")
        self.hint.grid(row=7, column=0, columnspan=3, sticky="w", pady=(9, 12))
        self.bar = ttk.Progressbar(area, mode="indeterminate")
        self.bar.grid(row=8, column=0, columnspan=3, sticky="ew")
        self.log = tk.Text(
            area,
            height=8,
            background="#e8eef0",
            relief="flat",
            padx=11,
            pady=9,
            font=("Consolas", 10),
            wrap="word",
            state="disabled",
        )
        self.log.grid(row=9, column=0, columnspan=3, sticky="nsew", pady=9)
        footer = ttk.Frame(area)
        footer.grid(row=10, columnspan=3, sticky="ew")
        self.run = ttk.Button(footer, text="开始处理", command=self.start)
        self.run.pack(side="left")
        ttk.Button(footer, text="查看照片复核页", command=self.review).pack(side="left", padx=7)
        ttk.Button(footer, text="查看图纸 PDF", command=self.preview).pack(side="left")
        self.state = ttk.Label(footer, text="就绪")
        self.state.pack(side="right")
        self.change()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(180, self.refresh)

    def change(self, *_):
        i = self.mode.current()
        self.rows[0][0].configure(text=["原片文件夹", "原片文件夹", "重建缓存", "站点 JSON", "无需原片"][i])
        self.rows[1][0].configure(text=["—", "模型交付目录", "标记 JSON（可选）", "—", "—"][i])
        for j, disabled in enumerate([i == 4, i not in (1, 2), i == 3, False, False]):
            for w in self.rows[j][1:]:
                w.configure(state="disabled" if disabled else "normal")
        self.vars[1].set("")
        self.hint.configure(
            text=[
                "选择已有环拍照片和一个新输出目录。重建缓存位于输出目录旁的同名 _work 文件夹，含本地照片，请勿上传。",
                "选择原片和包含 Data、Rebuild 的复核模型目录，工具将逐张核对文件指纹。",
                "选择上次的 _work 缓存。可打开复核页导出 marks.json，补录控制点或设备后用新目录重绘。",
                "从上一次的 site.json 重绘。请另选新的输出目录，保留上一版。",
                "生成虚构四腿塔示例，不需要航拍照片。可以用它先检查 CAD 格式。",
            ][i]
        )

    def browse(self, j):
        from tkinter import filedialog as fd

        if j == 3:
            path = fd.askdirectory(title="选择父目录，将在其中创建新文件夹")
            if path:
                out = Path(path) / "CAD-01"
                k = 1
                while out.exists() or out.with_name(out.name + "_work").exists():
                    k += 1
                    out = Path(path) / f"CAD-{k:02d}"
                self.vars[j].set(str(out))
        else:
            is_file = (
                j == 4 or (j == 1 and self.mode.current() == 2) or (j == 0 and self.mode.current() == 3)
            )
            value = fd.askopenfilename() if is_file else fd.askdirectory()
            if value:
                self.vars[j].set(value)

    def write(self, line):
        self.log.configure(state="normal")
        self.log.insert("end", line.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def start(self):
        from tkinter import messagebox

        if self.active:
            return
        source, extra, station, out, oda = [x.get().strip() for x in self.vars]
        mode = self.mode.current()
        try:
            args = command(mode, source, out, station, extra, self.format.current(), oda)
        except ValueError as e:
            messagebox.showerror("SiteCAD", str(e))
            return
        self.out = Path(out)
        self.work = Path(source) if mode == 2 else self.out.with_name(self.out.name + "_work")
        self.run.configure(state="disabled")
        self.active = True
        self.state.configure(text="正在处理")
        self.bar.start(20)
        self.write("开始　" + MODES[mode])
        threading.Thread(target=self.worker, args=(args,), daemon=True).start()

    def worker(self, args):
        try:
            exe = Path(sys.executable)
            if exe.name.lower() == "pythonw.exe":
                exe = exe.with_name("python.exe")
            child = subprocess.Popen(
                [str(exe), "-u", "-m", "sitecad", *args],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=dict(os.environ, PYTHONUTF8="1"),
                text=True,
                encoding="utf8",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            self.child = child
            for line in child.stdout:
                if ".cc:" not in line or any(
                    s in line
                    for s in ("Processed file [", "Processing block [", "Registering image #", "failed")
                ):
                    self.bus.put(line)
            self.bus.put(child.wait())
        except OSError as e:
            self.bus.put(str(e))
            self.bus.put(1)

    def refresh(self):
        while not self.bus.empty():
            line = self.bus.get_nowait()
            if isinstance(line, str):
                self.write(line)
            else:
                self.active = False
                self.bar.stop()
                self.run.configure(state="normal")
                self.state.configure(text="已完成" if line == 0 else "请查看日志")
        self.root.after(180, self.refresh)

    def show(self, path):
        if path and path.is_file():
            webbrowser.open(path.resolve().as_uri())
        else:
            self.write("文件尚未生成。")

    def preview(self):
        self.show(self.out / "SiteCAD.pdf" if self.out else None)

    def review(self):
        root = Path(self.vars[0].get()) if self.mode.current() == 2 else self.work
        self.show(root / "review.html" if root else None)

    def close(self):
        from tkinter import messagebox

        if self.active:
            if not messagebox.askyesno("退出", "处理尚未完成，确定停止本次任务并关闭？"):
                return
            if self.child and self.child.poll() is None:
                self.child.terminate()
        self.root.destroy()


def main():
    import tkinter as tk

    root = tk.Tk()
    Launcher(root)
    root.mainloop()
