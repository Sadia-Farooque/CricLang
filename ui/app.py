import os
import re
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from compiler import Compiler
from grammar import grammar_summary


class CricLangApp:
    BG = "#F4F1EA"
    PANEL = "#FFFDF8"
    PANEL_ALT = "#ECE8DF"
    INK = "#202A30"
    MUTED = "#737B7C"
    BORDER = "#DDD7CB"
    NAVY = "#213D52"
    ACCENT = "#B85C45"
    ACCENT_DARK = "#944934"
    GREEN = "#3F735A"
    RED = "#A34E45"
    YELLOW = "#C39A48"

    def __init__(self, root):
        self.root = root
        self.file_path = None
        self.compile_time = 0
        self.result = None
        self._configure_window()
        self._configure_styles()
        self._build_ui()
        self.load_sample("valid_match.cric")

    def _configure_window(self):
        self.root.title("CricLang")
        self.root.geometry("1180x760")
        self.root.minsize(900, 620)
        self.root.configure(bg=self.BG)
        try:
            self.root.tk.call("tk", "scaling", 1.15)
        except tk.TclError:
            pass

    def _configure_styles(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(".", background=self.PANEL, foreground=self.INK,
                        font=("Segoe UI", 10))
        style.configure("Treeview", background=self.PANEL, fieldbackground=self.PANEL,
                        foreground=self.INK, rowheight=25,
                        borderwidth=0, relief="flat",
                        font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background=self.PANEL_ALT,
                        foreground=self.INK, relief="flat",
                        font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", "#DDE7EA")],
                  foreground=[("selected", self.INK)])

        style.configure("Notebook", background=self.BG, borderwidth=0)
        style.configure("Notebook.Tab", background=self.PANEL_ALT,
                        foreground=self.MUTED, padding=(10, 7),
                        borderwidth=0,
                        font=("Segoe UI", 9, "bold"))
        style.map("Notebook.Tab",
                  background=[("selected", self.PANEL)],
                  foreground=[("selected", self.NAVY)])

    def _build_ui(self):
        header = tk.Frame(self.root, bg=self.NAVY, height=64)
        header.pack(fill="x")
        header.pack_propagate(False)

        brand = tk.Frame(header, bg=self.NAVY)
        brand.pack(side="left", padx=18)
        mark = tk.Label(brand, text="CL", bg=self.ACCENT, fg="#FFFFFF",
                        font=("Segoe UI", 11, "bold"), width=3, height=1)
        mark.pack(side="left", pady=15)
        title = tk.Label(brand, text="CricLang", bg=self.NAVY, fg="#FFFFFF",
                         font=("Segoe UI", 16, "bold"))
        title.pack(side="left", padx=10)
        subtitle = tk.Label(brand, text="Cricket language workbench",
                            bg=self.NAVY, fg="#C9D4DA",
                            font=("Segoe UI", 9))
        subtitle.pack(side="left", pady=3)

        for text, command in (("Open", self.open_file),
                              ("Save", self.save_file),
                              ("Save As", self.save_file_as),
                              ("Compile", self.compile)):
            button = tk.Label(header, text=text, bg=self.NAVY, fg="#FFFFFF",
                              font=("Segoe UI", 9, "bold"), padx=10, pady=7,
                              cursor="hand2")
            button.pack(side="right", padx=(2, 8), pady=16)
            button.bind("<Button-1>", lambda event, cb=command: cb())
            button.bind("<Enter>", lambda event, b=button: b.configure(fg="#E7C4BA"))
            button.bind("<Leave>", lambda event, b=button: b.configure(fg="#FFFFFF"))

        self._make_run_button(header)

        body = tk.Frame(self.root, bg=self.BG)
        body.pack(fill="both", expand=True, padx=12, pady=12)
        body.grid_columnconfigure(1, weight=3)
        body.grid_columnconfigure(2, weight=2)
        body.grid_rowconfigure(0, weight=1)

        sidebar = tk.Frame(body, bg=self.PANEL, highlightbackground=self.BORDER,
                           highlightthickness=1, width=210)
        sidebar.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        sidebar.grid_propagate(False)
        self._build_sidebar(sidebar)

        editor_card = tk.Frame(body, bg=self.PANEL, highlightbackground=self.BORDER,
                               highlightthickness=1)
        editor_card.grid(row=0, column=1, sticky="nsew", padx=(0, 10))
        self._build_editor(editor_card)

        output_card = tk.Frame(body, bg=self.PANEL, highlightbackground=self.BORDER,
                               highlightthickness=1)
        output_card.grid(row=0, column=2, sticky="nsew")
        self._build_output(output_card)

        status = tk.Frame(self.root, bg=self.PANEL_ALT, height=28)
        status.pack(fill="x", side="bottom")
        status.pack_propagate(False)
        self.status_text = tk.Label(status, text="Ready", bg=self.PANEL_ALT,
                                    fg=self.MUTED, anchor="w",
                                    font=("Segoe UI", 9), padx=12)
        self.status_text.pack(side="left", fill="x", expand=True)
        self.status_time = tk.Label(status, text="No file", bg=self.PANEL_ALT,
                                    fg=self.MUTED, font=("Segoe UI", 9), padx=12)
        self.status_time.pack(side="right")

    def _make_run_button(self, parent):
        button = tk.Label(parent, text="Run", bg=self.ACCENT, fg="#FFFFFF",
                          font=("Segoe UI", 9, "bold"), padx=16, pady=7,
                          cursor="hand2")
        button.pack(side="right", padx=(8, 18), pady=16)
        button.bind("<Button-1>", lambda event: self.compile())
        button.bind("<Enter>", lambda event: button.configure(bg=self.ACCENT_DARK))
        button.bind("<Leave>", lambda event: button.configure(bg=self.ACCENT))

    def _build_sidebar(self, parent):
        tk.Label(parent, text="EXAMPLES", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(
                     fill="x", padx=14, pady=(14, 8))

        examples_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "examples")
        names = [
            ("Valid match", "valid_match.cric"),
            ("Boundary case", "boundary_match.cric"),
            ("Syntax error", "invalid_syntax.cric"),
            ("Semantic error", "invalid_semantic.cric"),
        ]
        for label, filename in names:
            frame = tk.Frame(parent, bg=self.PANEL)
            frame.pack(fill="x", padx=8, pady=1)
            dot = tk.Label(frame, text="○", bg=self.PANEL, fg=self.BORDER,
                           font=("Segoe UI", 10))
            dot.pack(side="left", padx=(4, 7))
            item = tk.Label(frame, text=label, bg=self.PANEL, fg=self.INK,
                            font=("Segoe UI", 9), anchor="w", padx=2,
                            cursor="hand2")
            item.pack(side="left", fill="x", expand=True, pady=7)
            item.bind("<Button-1>",
                      lambda event, f=filename: self.load_sample(f))
            dot.bind("<Button-1>",
                     lambda event, f=filename: self.load_sample(f))

        separator = tk.Frame(parent, bg=self.BORDER, height=1)
        separator.pack(fill="x", padx=14, pady=14)

        tk.Label(parent, text="LANGUAGE", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8, "bold"), anchor="w").pack(
                     fill="x", padx=14, pady=(0, 8))
        info = tk.Frame(parent, bg=self.PANEL)
        info.pack(fill="x", padx=14)
        tk.Label(info, text="75 productions", bg=self.PANEL, fg=self.INK,
                 font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=3)
        tk.Label(info, text="12 semantic rules", bg=self.PANEL, fg=self.INK,
                 font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=3)
        tk.Label(info, text="T20 / ODI", bg=self.PANEL, fg=self.INK,
                 font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=3)

        tk.Label(parent, text="Python 3.8+", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8), anchor="w").pack(
                     side="bottom", fill="x", padx=14, pady=12)

    def _build_editor(self, parent):
        top = tk.Frame(parent, bg=self.PANEL, height=42)
        top.pack(fill="x")
        top.pack_propagate(False)
        self.editor_title = tk.Label(top, text="Untitled", bg=self.PANEL,
                                     fg=self.INK, font=("Segoe UI", 9, "bold"),
                                     padx=12)
        self.editor_title.pack(side="left", pady=10)
        tk.Label(top, text="CRIC", bg=self.PANEL, fg=self.MUTED,
                 font=("Segoe UI", 8, "bold"), padx=12).pack(side="right", pady=10)

        line_top = tk.Frame(parent, bg=self.PANEL, height=1)
        line_top.pack(fill="x")
        tk.Frame(line_top, bg=self.BORDER, height=1).pack(fill="x")

        text_area = tk.Frame(parent, bg=self.PANEL)
        text_area.pack(fill="both", expand=True)

        self.line_numbers = tk.Text(text_area, width=4, padx=7, pady=10,
                                    bg="#F1EEE6", fg="#9A9C98",
                                    font=("Consolas", 10),
                                    borderwidth=0, relief="flat",
                                    state="disabled", takefocus=False)
        self.line_numbers.pack(side="left", fill="y")

        self.editor = tk.Text(text_area, wrap="none", undo=True,
                              bg=self.PANEL, fg=self.INK,
                              insertbackground=self.INK,
                              font=("Consolas", 10),
                              padx=12, pady=10,
                              borderwidth=0, relief="flat",
                              selectbackground="#CDDDE2")
        self.editor.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(text_area, orient="vertical",
                                  command=self._scroll_editor)
        scrollbar.pack(side="right", fill="y")
        self.editor.configure(yscrollcommand=scrollbar.set)

        self.editor.bind("<<Modified>>", lambda event: self._on_editor_changed())
        self.editor.bind("<Configure>", lambda event: self._update_line_numbers())
        self.editor.bind("<MouseWheel>", lambda event: self._update_line_numbers())
        self.editor.bind("<KeyRelease>", lambda event: self._update_line_numbers())
        self.editor.bind("<ButtonRelease>", lambda event: self._update_line_numbers())

        self._configure_editor_tags()

    def _configure_editor_tags(self):
        self.editor.tag_configure("keyword", foreground="#315E79")
        self.editor.tag_configure("stat", foreground="#7A6042")
        self.editor.tag_configure("string", foreground=self.GREEN)
        self.editor.tag_configure("comment", foreground="#92958F")
        self.editor.tag_configure("number", foreground=self.ACCENT)
        self.editor.tag_configure("error", background="#F2D6D1")

    def _scroll_editor(self, *args):
        self.editor.yview(*args)
        self.line_numbers.yview(*args)
        self._update_line_numbers()

    def _update_line_numbers(self):
        if not hasattr(self, "line_numbers"):
            return
        first = self.editor.index("@0,0")
        last = self.editor.index("@0," + str(self.editor.winfo_height()))
        first_line = int(first.split(".")[0])
        last_line = int(last.split(".")[0])
        numbers = "\n".join(str(i) for i in range(first_line, last_line + 1))
        self.line_numbers.configure(state="normal")
        self.line_numbers.delete("1.0", "end")
        self.line_numbers.insert("1.0", numbers)
        self.line_numbers.configure(state="disabled")
        self.line_numbers.yview_moveto(self.editor.yview()[0])

    def _on_editor_changed(self):
        self.editor.edit_modified(False)
        self._highlight_editor()
        self._update_line_numbers()

    def _highlight_editor(self):
        text = self.editor.get("1.0", "end-1c")
        for tag in ("keyword", "stat", "string", "comment", "number", "error"):
            self.editor.tag_remove(tag, "1.0", "end")

        for match in re.finditer(r"//.*$", text, re.MULTILINE):
            self.editor.tag_add("comment", f"1.0+{match.start()}c",
                                f"1.0+{match.end()}c")

        keywords = ("match|format|t20|odi|team|innings|vs|over|by|dot|out|"
                    "bowled|lbw|caught|runout|stumped|let|print|if|else|while")
        for match in re.finditer(r"\b(" + keywords + r")\b", text):
            self.editor.tag_add("keyword", f"1.0+{match.start()}c",
                                f"1.0+{match.end()}c")
        for match in re.finditer(r"\b(score|wickets|overs|runrate|runs|balls|extras)\b",
                                 text):
            self.editor.tag_add("stat", f"1.0+{match.start()}c",
                                f"1.0+{match.end()}c")
        for match in re.finditer(r'"[^"\n]*"', text):
            self.editor.tag_add("string", f"1.0+{match.start()}c",
                                f"1.0+{match.end()}c")
        for match in re.finditer(r"\b\d+(?:\.\d+)?(?:/\d+)?(?:wd|nb|lb|b)?\b", text):
            self.editor.tag_add("number", f"1.0+{match.start()}c",
                                f"1.0+{match.end()}c")

    def _build_output(self, parent):
        top = tk.Frame(parent, bg=self.PANEL, height=42)
        top.pack(fill="x")
        top.pack_propagate(False)
        self.result_title = tk.Label(top, text="WORKBENCH", bg=self.PANEL,
                                     fg=self.MUTED, font=("Segoe UI", 8, "bold"),
                                     padx=12)
        self.result_title.pack(side="left", pady=10)

        notebook = ttk.Notebook(parent)
        notebook.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self.console = self._text_tab(notebook, "Console")
        self.diagnostics = self._tree_tab(
            notebook, "Diagnostics",
            ("phase", "location", "message", "recovery"),
            (70, 75, 280, 150))

        self.scorecard = self._text_tab(notebook, "Scorecard")
        self.tokens = self._tree_tab(
            notebook, "Tokens",
            ("type", "lexeme", "line", "column"),
            (90, 130, 55, 55))
        self.parse_tree = self._tree_tab(
            notebook, "Parse Tree", ("node", "production"), (300, 180))
        self.symbols = self._tree_tab(
            notebook, "Symbols", ("name", "kind", "type", "details"), (110, 75, 70, 180))
        self.rules = self._tree_tab(
            notebook, "Rules", ("rule", "check", "status"), (55, 300, 70))
        self.tac = self._text_tab(notebook, "TAC")
        self.grammar = self._text_tab(notebook, "Grammar")

        self.diagnostics.bind("<Double-1>", self._jump_to_diagnostic)

    def _text_tab(self, notebook, name):
        frame = tk.Frame(notebook, bg=self.PANEL)
        text = tk.Text(frame, wrap="word", bg=self.PANEL, fg=self.INK,
                       font=("Consolas", 9), padx=12, pady=10,
                       borderwidth=0, relief="flat", state="disabled")
        text.pack(fill="both", expand=True)
        notebook.add(frame, text=name)
        return text

    def _tree_tab(self, notebook, name, columns, widths):
        frame = tk.Frame(notebook, bg=self.PANEL)
        tree = ttk.Treeview(frame, columns=columns, show="headings")
        for column, width in zip(columns, widths):
            tree.heading(column, text=column.upper())
            tree.column(column, width=width, stretch=True,
                        anchor="w")
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vertical.set)
        tree.pack(side="left", fill="both", expand=True)
        vertical.pack(side="right", fill="y")
        notebook.add(frame, text=name)
        return tree

    def _set_text(self, widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def load_sample(self, filename):
        base = os.path.join(os.path.dirname(os.path.dirname(__file__)), "examples")
        path = os.path.join(base, filename)
        try:
            with open(path, "r", encoding="utf-8") as handle:
                source = handle.read()
        except OSError as error:
            messagebox.showerror("Could not open sample", str(error))
            return
        self.file_path = path
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", source)
        self.editor.edit_modified(False)
        self.editor_title.configure(text=filename)
        self.status_time.configure(text=filename)
        self._highlight_editor()
        self._update_line_numbers()
        self.compile()

    def open_file(self):
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Open CricLang source",
            filetypes=(("CricLang source", "*.cric"), ("All files", "*.*")))
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as handle:
                source = handle.read()
        except OSError as error:
            messagebox.showerror("Could not open file", str(error))
            return
        self.file_path = path
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", source)
        self.editor.edit_modified(False)
        self.editor_title.configure(text=os.path.basename(path))
        self.status_time.configure(text=os.path.basename(path))
        self._highlight_editor()
        self._update_line_numbers()
        self.compile()

    def save_file(self):
        if not self.file_path or not self.file_path.endswith(".cric"):
            return self.save_file_as()
        try:
            with open(self.file_path, "w", encoding="utf-8") as handle:
                handle.write(self.editor.get("1.0", "end-1c"))
            self.status_text.configure(text="File saved")
            return True
        except OSError as error:
            messagebox.showerror("Could not save file", str(error))
            return False

    def save_file_as(self):
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save CricLang source",
            defaultextension=".cric",
            filetypes=(("CricLang source", "*.cric"), ("All files", "*.*")))
        if not path:
            return False
        self.file_path = path
        self.editor_title.configure(text=os.path.basename(path))
        self.status_time.configure(text=os.path.basename(path))
        return self.save_file()

    def compile(self):
        source = self.editor.get("1.0", "end-1c")
        started = time.perf_counter()
        try:
            result = Compiler(run=True).compile(source)
        except Exception as error:
            messagebox.showerror("Compiler failure", str(error))
            self.status_text.configure(text="Compiler failure")
            return
        self.result = result
        self.compile_time = (time.perf_counter() - started) * 1000

        self._render_diagnostics(result)
        self._render_tokens(result)
        self._render_parse_tree(result)
        self._render_symbols(result)
        self._render_rules(result)
        self._render_tac(result)
        self._render_grammar()
        self._render_console(result)
        self._render_scorecard(result)

        if result.success:
            self.status_text.configure(
                text=f"Compiled successfully  ·  {len(result.tokens)} tokens  ·  {self.compile_time:.1f} ms")
        else:
            self.status_text.configure(
                text=f"{len(result.errors)} error(s)  ·  {self.compile_time:.1f} ms")

    def _clear_tree(self, tree):
        for item in tree.get_children():
            tree.delete(item)

    def _render_diagnostics(self, result):
        self._clear_tree(self.diagnostics)
        for error in result.errors:
            location = f"{error.line}:{error.col}"
            recovery = getattr(error, "recovery", "")
            rule = getattr(error, "rule", None)
            phase = getattr(error, "phase", "Semantic" if rule else "Error")
            self.diagnostics.insert("", "end", values=(phase, location,
                                                       error.message, recovery),
                                    tags=(str(error.line),))
        if not result.errors:
            self.diagnostics.insert("", "end", values=("OK", "—",
                                                       "No errors found", "—"))
        self.diagnostics.tag_configure("error", foreground=self.RED)

    def _jump_to_diagnostic(self, event):
        selection = self.diagnostics.selection()
        if not selection:
            return
        values = self.diagnostics.item(selection[0], "values")
        location = values[1]
        if ":" not in location:
            return
        line, column = (int(part) for part in location.split(":"))
        self.editor.mark_set("insert", f"{line}.{max(column - 1, 0)}")
        self.editor.see("insert")
        self.editor.focus_set()

    def _render_tokens(self, result):
        self._clear_tree(self.tokens)
        for token in result.tokens:
            if token.type == "$":
                lexeme = "EOF"
            else:
                lexeme = token.lexeme
            self.tokens.insert("", "end", values=(token.type, lexeme,
                                                   token.line, token.col))

    def _render_parse_tree(self, result):
        self._clear_tree(self.parse_tree)
        if result.parse_tree is None:
            return

        def add(node, parent=""):
            production = node.prod if node.prod is not None else ""
            label = node.to_dict()["label"]
            item = self.parse_tree.insert(parent, "end", text="", values=(label,
                                                                          production))
            for child in node.children:
                add(child, item)

        add(result.parse_tree)

    def _render_symbols(self, result):
        self._clear_tree(self.symbols)
        for row in result.symbol_table:
            self.symbols.insert("", "end", values=(row["name"], row["kind"],
                                                   row["type"], row["info"]))

    def _render_rules(self, result):
        self._clear_tree(self.rules)
        for rule in result.rule_report:
            status = "PASS" if rule["fails"] == 0 else "FAIL"
            self.rules.insert("", "end", values=(rule["rule"], rule["text"],
                                                 status))

    def _render_tac(self, result):
        text = "\n".join(str(instruction) for instruction in result.tac)
        self._set_text(self.tac, text or "No TAC generated.")

    def _render_grammar(self):
        summary = grammar_summary()
        lines = [
            f"{summary['rows']} nonterminals × {summary['cols']} terminals",
            f"{summary['filled']} table cells · {len(summary['conflicts'])} conflicts",
            "",
            "PRODUCTIONS",
        ]
        lines.extend(summary["productions"])
        lines.extend(["", "FIRST"])
        lines.extend(f"{name}: {' '.join(values)}" for name, values in
                     summary["first"].items())
        lines.extend(["", "FOLLOW"])
        lines.extend(f"{name}: {' '.join(values)}" for name, values in
                     summary["follow"].items())
        self._set_text(self.grammar, "\n".join(lines))

    def _render_console(self, result):
        lines = []
        if result.errors:
            lines.append(f"{len(result.errors)} issue(s) reported")
            for error in result.errors:
                lines.append(f"[{error.phase}] {error.line}:{error.col}  {error.message}")
        elif result.output:
            lines.extend(result.output)
        else:
            lines.append("Program completed successfully.")
        self._set_text(self.console, "\n".join(lines))

    def _render_scorecard(self, result):
        lines = []
        for index, inn in enumerate(result.innings, 1):
            lines.append(
                f"INNINGS {index}")
            lines.append(
                f"{inn['bat']}  vs  {inn['bowl']}")
            lines.append(
                f"{inn['runs']}/{inn['wickets']}  ·  {inn['overs']:.1f} overs  ·  extras {inn['extras']}")
            lines.append("")
            for batter, runs in inn["bat_runs"].items():
                balls = inn["bat_balls"].get(batter, 0)
                status = inn["dismissals"].get(batter, "not out")
                lines.append(f"{batter:<12} {runs:>3} ({balls})  {status}")
            lines.append("")
        self._set_text(self.scorecard, "\n".join(lines).rstrip() or "No innings to show.")


def launch():
    root = tk.Tk()
    app = CricLangApp(root)
    root.mainloop()
