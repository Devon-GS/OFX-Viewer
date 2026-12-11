import csv
import html
import re
import sys
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


@dataclass
class Transaction:
    trntype: str = ""
    dtposted_raw: str = ""
    date_display: str = ""
    amount: Decimal = Decimal("0.00")
    fitid: str = ""
    name: str = ""
    memo: str = ""
    checknum: str = ""
    refnum: str = ""
    extra: dict[str, str] = field(default_factory=dict)


@dataclass
class AccountStatement:
    kind: str = "Bank"  # "Bank" or "Credit Card"
    currency: str = ""
    bank_id: str = ""
    branch_id: str = ""
    acct_id: str = ""
    acct_type: str = ""
    dtstart: str = ""
    dtend: str = ""
    ledger_bal: str = ""
    ledger_dt: str = ""
    avail_bal: str = ""
    avail_dt: str = ""
    transactions: list[Transaction] = field(default_factory=list)

    @property
    def label(self) -> str:
        acct = self.acct_id or "Unknown Account"
        subtype = f" ({self.acct_type})" if self.acct_type else ""
        return f"{self.kind}{subtype} - {acct}"


def decode_ofx_bytes(raw: bytes) -> str:
    """Detect encoding from OFX SGML headers or XML declaration."""
    head = raw[:1024].decode("latin-1", errors="ignore")
    encoding = "utf-8"

    if re.search(r"ENCODING\s*:\s*UTF-?8", head, re.IGNORECASE):
        encoding = "utf-8"
    elif re.search(r"CHARSET\s*:\s*1252", head, re.IGNORECASE):
        encoding = "cp1252"
    elif re.search(r"CHARSET\s*:\s*ISO-8859-1", head, re.IGNORECASE):
        encoding = "iso-8859-1"
    else:
        xml_enc = re.search(r'encoding=["\']([^"\']+)["\']', head, re.IGNORECASE)
        if xml_enc:
            encoding = xml_enc.group(1)

    for enc in (encoding, "utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def format_ofx_date(raw_date: str) -> str:
    """Convert OFX date (e.g., 20261201120000[0:GMT]) to YYYY-MM-DD (HH:MM)."""
    cleaned = raw_date.strip()
    match = re.match(r"^(\d{4})(\d{2})(\d{2})(?:(\d{2})(\d{2}))?", cleaned)
    if not match:
        return cleaned
    year, month, day, hour, minute = match.groups()
    if hour and minute and (hour != "00" or minute != "00"):
        return f"{year}-{month}-{day} {hour}:{minute}"
    return f"{year}-{month}-{day}"


def parse_decimal(value: str) -> Decimal:
    cleaned = value.strip().replace(" ", "")
    if "," in cleaned and "." not in cleaned:
        cleaned = cleaned.replace(",", ".")
    else:
        cleaned = cleaned.replace(",", "")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return Decimal("0.00")


def extract_leaf_tags(block: str) -> dict[str, str]:
    """Extract <TAG>value pairs from either OFX v1 SGML or OFX v2 XML."""
    tags: dict[str, str] = {}
    for match in re.finditer(r"<([A-Za-z0-9_.-]+)(?:\s[^>]*)?>([^<]*)", block):
        tag = match.group(1).upper()
        val = html.unescape(match.group(2)).strip()
        if val:
            tags[tag] = val
    return tags


def extract_blocks(text: str, tag_name: str) -> list[str]:
    pattern = re.compile(
        rf"<{tag_name}\b[^>]*>(.*?)</{tag_name}>",
        re.IGNORECASE | re.DOTALL,
    )
    return pattern.findall(text)


def parse_transactions(tran_list_text: str) -> list[Transaction]:
    transactions: list[Transaction] = []
    known_keys = {
        "TRNTYPE", "DTPOSTED", "TRNAMT", "FITID",
        "NAME", "MEMO", "CHECKNUM", "REFNUM",
    }

    for trn_block in extract_blocks(tran_list_text, "STMTTRN"):
        fields = extract_leaf_tags(trn_block)
        dt_raw = fields.get("DTPOSTED", "")
        tx = Transaction(
            trntype=fields.get("TRNTYPE", ""),
            dtposted_raw=dt_raw,
            date_display=format_ofx_date(dt_raw),
            amount=parse_decimal(fields.get("TRNAMT", "0")),
            fitid=fields.get("FITID", ""),
            name=fields.get("NAME", ""),
            memo=fields.get("MEMO", ""),
            checknum=fields.get("CHECKNUM", ""),
            refnum=fields.get("REFNUM", ""),
            extra={k: v for k, v in fields.items() if k not in known_keys},
        )
        transactions.append(tx)
    return transactions


def parse_statement_block(block: str, kind: str) -> AccountStatement:
    stmt = AccountStatement(kind=kind)

    header_part = re.split(r"<BANKTRANLIST\b", block, maxsplit=1, flags=re.IGNORECASE)[0]
    header_fields = extract_leaf_tags(header_part)
    stmt.currency = header_fields.get("CURDEF", "")

    acct_tag = "BANKACCTFROM" if kind == "Bank" else "CCACCTFROM"
    acct_blocks = extract_blocks(block, acct_tag)
    if acct_blocks:
        acct_fields = extract_leaf_tags(acct_blocks[0])
        stmt.bank_id = acct_fields.get("BANKID", "")
        stmt.branch_id = acct_fields.get("BRANCHID", "")
        stmt.acct_id = acct_fields.get("ACCTID", "")
        stmt.acct_type = acct_fields.get("ACCTTYPE", "")

    tran_lists = extract_blocks(block, "BANKTRANLIST")
    if tran_lists:
        tl_block = tran_lists[0]
        tl_header = re.split(r"<STMTTRN\b", tl_block, maxsplit=1, flags=re.IGNORECASE)[0]
        tl_fields = extract_leaf_tags(tl_header)
        stmt.dtstart = format_ofx_date(tl_fields.get("DTSTART", ""))
        stmt.dtend = format_ofx_date(tl_fields.get("DTEND", ""))
        stmt.transactions = parse_transactions(tl_block)

    ledger_blocks = extract_blocks(block, "LEDGERBAL")
    if ledger_blocks:
        lb = extract_leaf_tags(ledger_blocks[0])
        stmt.ledger_bal = lb.get("BALAMT", "")
        stmt.ledger_dt = format_ofx_date(lb.get("DTASOF", ""))

    avail_blocks = extract_blocks(block, "AVAILBAL")
    if avail_blocks:
        ab = extract_leaf_tags(avail_blocks[0])
        stmt.avail_bal = ab.get("BALAMT", "")
        stmt.avail_dt = format_ofx_date(ab.get("DTASOF", ""))

    return stmt


def parse_ofx_file(filepath: Path) -> list[AccountStatement]:
    text = decode_ofx_bytes(filepath.read_bytes())
    statements: list[AccountStatement] = []

    for bank_block in extract_blocks(text, "STMTRS"):
        statements.append(parse_statement_block(bank_block, kind="Bank"))

    for cc_block in extract_blocks(text, "CCSTMTRS"):
        statements.append(parse_statement_block(cc_block, kind="Credit Card"))

    if not statements:
        txs = parse_transactions(text)
        if txs:
            statements.append(AccountStatement(kind="Statement", transactions=txs))

    return statements


class OFXViewerApp:
    def __init__(self, root: tk.Tk, initial_file: str | None = None):
        self.root = root
        self.root.title("OFX Viewer")
        self.root.geometry("1080x680")
        self.root.minsize(820, 500)

        self.statements: list[AccountStatement] = []
        self.current_statement: AccountStatement | None = None
        self.filtered_transactions: list[Transaction] = []
        self.row_to_tx: dict[str, Transaction] = {}
        self.sort_col: str = "date"
        self.sort_reverse: bool = True
        self.status_after_id: str | None = None

        self._build_ui()
        self._bind_shortcuts()

        if initial_file:
            self.load_file(Path(initial_file))

    def _build_ui(self) -> None:
        # Top toolbar
        toolbar = ttk.Frame(self.root, padding=(10, 8))
        toolbar.pack(fill=tk.X)

        ttk.Button(toolbar, text="Open OFX File...", command=self.open_file_dialog).pack(side=tk.LEFT)
        self.copy_name_btn = ttk.Button(
            toolbar, text="Copy Name", command=self.copy_selected_name, state=tk.DISABLED
        )
        self.copy_name_btn.pack(side=tk.LEFT, padx=(8, 0))

        self.export_btn = ttk.Button(
            toolbar, text="Export CSV...", command=self.export_csv, state=tk.DISABLED
        )
        self.export_btn.pack(side=tk.LEFT, padx=(8, 0))

        self.file_label = ttk.Label(toolbar, text="No file loaded", foreground="#555555")
        self.file_label.pack(side=tk.LEFT, padx=(14, 0))

        self.acct_var = tk.StringVar()
        self.acct_combo = ttk.Combobox(
            toolbar, textvariable=self.acct_var, state="disabled", width=36
        )
        self.acct_combo.pack(side=tk.RIGHT)
        self.acct_combo.bind("<<ComboboxSelected>>", self._on_account_selected)
        ttk.Label(toolbar, text="Account:").pack(side=tk.RIGHT, padx=(0, 6))

        # Summary card
        summary_frame = ttk.LabelFrame(self.root, text="Statement Summary", padding=(10, 6))
        summary_frame.pack(fill=tk.X, padx=10, pady=(0, 8))

        self.summary_vars: dict[str, tk.StringVar] = {
            "account": tk.StringVar(value="-"),
            "period": tk.StringVar(value="-"),
            "ledger": tk.StringVar(value="-"),
            "avail": tk.StringVar(value="-"),
            "credits": tk.StringVar(value="-"),
            "debits": tk.StringVar(value="-"),
            "net": tk.StringVar(value="-"),
            "count": tk.StringVar(value="0"),
        }

        grid_items = [
            ("Account:", "account", 0, 0),
            ("Period:", "period", 0, 2),
            ("Ledger Bal:", "ledger", 0, 4),
            ("Available Bal:", "avail", 0, 6),
            ("Transactions:", "count", 1, 0),
            ("Total Credits:", "credits", 1, 2),
            ("Total Debits:", "debits", 1, 4),
            ("Net Change:", "net", 1, 6),
        ]
        for label_text, key, row, col in grid_items:
            ttk.Label(summary_frame, text=label_text, font=("TkDefaultFont", 9, "bold")).grid(
                row=row, column=col, sticky=tk.W, padx=(0, 4), pady=2
            )
            ttk.Label(summary_frame, textvariable=self.summary_vars[key]).grid(
                row=row, column=col + 1, sticky=tk.W, padx=(0, 18), pady=2
            )

        # Search & filter bar
        filter_bar = ttk.Frame(self.root, padding=(10, 0, 10, 6))
        filter_bar.pack(fill=tk.X)

        ttk.Label(filter_bar, text="Search:").pack(side=tk.LEFT)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.apply_filters())
        search_entry = ttk.Entry(filter_bar, textvariable=self.search_var, width=32)
        search_entry.pack(side=tk.LEFT, padx=(6, 12))

        ttk.Label(filter_bar, text="Show:").pack(side=tk.LEFT)
        self.type_filter_var = tk.StringVar(value="All")
        for opt in ("All", "Credits", "Debits"):
            ttk.Radiobutton(
                filter_bar,
                text=opt,
                value=opt,
                variable=self.type_filter_var,
                command=self.apply_filters,
            ).pack(side=tk.LEFT, padx=(4, 4))

        ttk.Button(filter_bar, text="Clear", command=self._clear_filters).pack(side=tk.LEFT, padx=(8, 0))
        self.showing_label = ttk.Label(filter_bar, text="", foreground="#555555")
        self.showing_label.pack(side=tk.RIGHT)

        # Bottom status bar (packed before table_frame so it stays pinned at bottom)
        status_bar = ttk.Frame(self.root, padding=(10, 0, 10, 6))
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        self.status_var = tk.StringVar(
            value="Tip: Right-click a row or press Ctrl+C / Cmd+C to copy Name / Payee."
        )
        ttk.Label(status_bar, textvariable=self.status_var, foreground="#555555").pack(side=tk.LEFT)

        # Transactions Treeview
        table_frame = ttk.Frame(self.root, padding=(10, 0, 10, 6))
        table_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("date", "type", "name", "memo", "amount", "fitid")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")

        headings = {
            "date": ("Date", 135, tk.W),
            "type": ("Type", 90, tk.W),
            "name": ("Name / Payee", 240, tk.W),
            "memo": ("Memo", 280, tk.W),
            "amount": ("Amount", 115, tk.E),
            "fitid": ("FITID", 150, tk.W),
        }
        for col, (text, width, anchor) in headings.items():
            self.tree.heading(col, text=text, command=lambda c=col: self._sort_by(c))
            self.tree.column(col, width=width, anchor=anchor)

        self.tree.tag_configure("credit", foreground="#137333")
        self.tree.tag_configure("debit", foreground="#b3261e")

        yscroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.tree.yview)
        xscroll = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        # Context menu for copying fields
        self.context_menu = tk.Menu(self.root, tearoff=0)
        self.context_menu.add_command(label="Copy Name / Payee", command=self.copy_selected_name)
        self.context_menu.add_command(label="Copy Memo", command=self.copy_selected_memo)
        self.context_menu.add_command(label="Copy Amount", command=self.copy_selected_amount)
        self.context_menu.add_separator()
        self.context_menu.add_command(
            label="View Details...", command=lambda: self._show_tx_details()
        )

        self.tree.bind("<Double-1>", self._show_tx_details)
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-o>", lambda _: self.open_file_dialog())
        self.root.bind("<Command-o>", lambda _: self.open_file_dialog())

        # Bind copy shortcuts directly on the Treeview so Search Entry copy still works normally
        self.tree.bind("<Control-c>", lambda _: self.copy_selected_name())
        self.tree.bind("<Command-c>", lambda _: self.copy_selected_name())

        if sys.platform == "darwin":
            self.tree.bind("<Button-2>", self._show_context_menu)
            self.tree.bind("<Control-Button-1>", self._show_context_menu)
        else:
            self.tree.bind("<Button-3>", self._show_context_menu)

    def _set_status(self, message: str, duration_ms: int = 4000) -> None:
        if self.status_after_id is not None:
            self.root.after_cancel(self.status_after_id)
            self.status_after_id = None
        self.status_var.set(message)
        if duration_ms > 0:
            self.status_after_id = self.root.after(
                duration_ms,
                lambda: self.status_var.set(
                    "Tip: Right-click a row or press Ctrl+C / Cmd+C to copy Name / Payee."
                ),
            )

    def _get_selected_tx(self) -> Transaction | None:
        selected = self.tree.selection()
        if not selected:
            return None
        return self.row_to_tx.get(selected[0])

    def _on_tree_select(self, _event: tk.Event) -> None:
        tx = self._get_selected_tx()
        state = tk.NORMAL if (tx and tx.name) else tk.DISABLED
        self.copy_name_btn.config(state=state)

    def _show_context_menu(self, event: tk.Event) -> None:
        row_id = self.tree.identify_row(event.y)
        if not row_id:
            return
        self.tree.selection_set(row_id)
        self.tree.focus(row_id)

        tx = self.row_to_tx.get(row_id)
        if not tx:
            return

        self.context_menu.entryconfig("Copy Name / Payee", state=tk.NORMAL if tx.name else tk.DISABLED)
        self.context_menu.entryconfig("Copy Memo", state=tk.NORMAL if tx.memo else tk.DISABLED)

        try:
            self.context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.context_menu.grab_release()

    def _copy_to_clipboard(self, text: str, label: str) -> None:
        if not text:
            self._set_status(f"Nothing to copy ({label} is empty).")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update_idletasks()
        preview = text if len(text) <= 45 else text[:42] + "..."
        self._set_status(f'Copied {label}: "{preview}"')

    def copy_selected_name(self) -> None:
        tx = self._get_selected_tx()
        if tx:
            self._copy_to_clipboard(tx.name, "Name / Payee")

    def copy_selected_memo(self) -> None:
        tx = self._get_selected_tx()
        if tx:
            self._copy_to_clipboard(tx.memo, "Memo")

    def copy_selected_amount(self) -> None:
        tx = self._get_selected_tx()
        if tx:
            self._copy_to_clipboard(f"{tx.amount:.2f}", "Amount")

    def open_file_dialog(self) -> None:
        filepath = filedialog.askopenfilename(
            title="Select an OFX / QFX file",
            filetypes=[("OFX / QFX files", "*.ofx *.qfx"), ("All files", "*.*")],
        )
        if filepath:
            self.load_file(Path(filepath))

    def load_file(self, filepath: Path) -> None:
        try:
            statements = parse_ofx_file(filepath)
        except Exception as exc:
            messagebox.showerror("Error Reading File", f"Could not parse {filepath.name}:\n{exc}")
            return

        if not statements:
            messagebox.showwarning(
                "No Statements Found",
                "The file was read, but no OFX statements or transactions were found.",
            )
            return

        self.statements = statements
        self.file_label.config(text=str(filepath.name))
        self.export_btn.config(state=tk.NORMAL)

        labels = [s.label for s in statements]
        self.acct_combo["values"] = labels
        self.acct_combo.current(0)
        self.acct_combo.config(state="readonly" if len(statements) > 1 else "disabled")

        self._select_statement(0)

    def _on_account_selected(self, _event: tk.Event) -> None:
        idx = self.acct_combo.current()
        if idx >= 0:
            self._select_statement(idx)

    def _select_statement(self, index: int) -> None:
        stmt = self.statements[index]
        self.current_statement = stmt
        cur = f"{stmt.currency} " if stmt.currency else ""

        acct_parts = [p for p in (stmt.bank_id, stmt.acct_id) if p]
        acct_str = " / ".join(acct_parts) if acct_parts else stmt.kind
        if stmt.acct_type:
            acct_str += f" ({stmt.acct_type})"

        period = f"{stmt.dtstart} to {stmt.dtend}" if (stmt.dtstart or stmt.dtend) else "-"
        ledger = f"{cur}{stmt.ledger_bal}" if stmt.ledger_bal else "-"
        if stmt.ledger_dt and ledger != "-":
            ledger += f" ({stmt.ledger_dt})"

        avail = f"{cur}{stmt.avail_bal}" if stmt.avail_bal else "-"
        if stmt.avail_dt and avail != "-":
            avail += f" ({stmt.avail_dt})"

        credits = sum((t.amount for t in stmt.transactions if t.amount > 0), Decimal("0.00"))
        debits = sum((t.amount for t in stmt.transactions if t.amount < 0), Decimal("0.00"))
        net = credits + debits

        self.summary_vars["account"].set(acct_str)
        self.summary_vars["period"].set(period)
        self.summary_vars["ledger"].set(ledger)
        self.summary_vars["avail"].set(avail)
        self.summary_vars["count"].set(str(len(stmt.transactions)))
        self.summary_vars["credits"].set(f"{cur}{credits:,.2f}")
        self.summary_vars["debits"].set(f"{cur}{debits:,.2f}")
        self.summary_vars["net"].set(f"{cur}{net:,.2f}")

        self.apply_filters()

    def _clear_filters(self) -> None:
        self.search_var.set("")
        self.type_filter_var.set("All")
        self.apply_filters()

    def _sort_by(self, col: str) -> None:
        if self.sort_col == col:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_col = col
            self.sort_reverse = col in ("date", "amount")
        self._populate_tree()

    def apply_filters(self) -> None:
        if not self.current_statement:
            return

        query = self.search_var.get().strip().lower()
        mode = self.type_filter_var.get()

        filtered = []
        for tx in self.current_statement.transactions:
            if mode == "Credits" and tx.amount <= 0:
                continue
            if mode == "Debits" and tx.amount >= 0:
                continue
            if query:
                haystack = " ".join(
                    (tx.date_display, tx.trntype, tx.name, tx.memo, f"{tx.amount:.2f}", tx.fitid)
                ).lower()
                if query not in haystack:
                    continue
            filtered.append(tx)

        self.filtered_transactions = filtered
        self._populate_tree()

    def _populate_tree(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self.row_to_tx.clear()
        self.copy_name_btn.config(state=tk.DISABLED)

        key_funcs = {
            "date": lambda t: t.dtposted_raw,
            "type": lambda t: t.trntype.lower(),
            "name": lambda t: t.name.lower(),
            "memo": lambda t: t.memo.lower(),
            "amount": lambda t: t.amount,
            "fitid": lambda t: t.fitid.lower(),
        }
        sorted_txs = sorted(
            self.filtered_transactions,
            key=key_funcs.get(self.sort_col, key_funcs["date"]),
            reverse=self.sort_reverse,
        )

        for tx in sorted_txs:
            tag = "credit" if tx.amount > 0 else ("debit" if tx.amount < 0 else "")
            amt_str = f"{tx.amount:+,.2f}" if tx.amount != 0 else "0.00"
            iid = self.tree.insert(
                "",
                tk.END,
                values=(tx.date_display, tx.trntype, tx.name, tx.memo, amt_str, tx.fitid),
                tags=(tag,) if tag else (),
            )
            self.row_to_tx[iid] = tx

        total = len(self.current_statement.transactions) if self.current_statement else 0
        self.showing_label.config(text=f"Showing {len(sorted_txs)} of {total} transactions")

    def _show_tx_details(self, _event: tk.Event | None = None) -> None:
        tx = self._get_selected_tx()
        if not tx:
            return

        win = tk.Toplevel(self.root)
        win.title("Transaction Details")
        win.geometry("460x350")
        win.transient(self.root)

        frame = ttk.Frame(win, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        fields = [
            ("Date Posted", f"{tx.date_display} ({tx.dtposted_raw})"),
            ("Type", tx.trntype),
            ("Name / Payee", tx.name),
            ("Memo", tx.memo),
            ("Amount", f"{tx.amount:,.2f}"),
            ("FITID", tx.fitid),
            ("Check #", tx.checknum),
            ("Ref #", tx.refnum),
        ]
        for k, v in tx.extra.items():
            fields.append((k, v))

        row_idx = 0
        for label, val in fields:
            if not val:
                continue
            ttk.Label(frame, text=f"{label}:", font=("TkDefaultFont", 9, "bold")).grid(
                row=row_idx, column=0, sticky=tk.NW, padx=(0, 10), pady=3
            )
            ttk.Label(frame, text=val, wraplength=310).grid(
                row=row_idx, column=1, sticky=tk.W, pady=3
            )
            row_idx += 1

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=row_idx, column=0, columnspan=2, pady=(14, 0))

        copy_btn = ttk.Button(
            btn_frame,
            text="Copy Name",
            command=lambda: self._copy_to_clipboard(tx.name, "Name / Payee"),
            state=tk.NORMAL if tx.name else tk.DISABLED,
        )
        copy_btn.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(btn_frame, text="Close", command=win.destroy).pack(side=tk.LEFT)

    def export_csv(self) -> None:
        if not self.filtered_transactions:
            messagebox.showinfo("Nothing to Export", "There are no displayed transactions to export.")
            return

        save_path = filedialog.asksaveasfilename(
            title="Export Transactions to CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not save_path:
            return

        with open(save_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Date", "Type", "Name", "Memo", "Amount", "FITID", "CheckNum", "RefNum"])
            for tx in self.filtered_transactions:
                writer.writerow([
                    tx.date_display,
                    tx.trntype,
                    tx.name,
                    tx.memo,
                    f"{tx.amount:.2f}",
                    tx.fitid,
                    tx.checknum,
                    tx.refnum,
                ])
        messagebox.showinfo("Export Complete", f"Exported {len(self.filtered_transactions)} transactions.")


def main() -> None:
    root = tk.Tk()
    initial_file = sys.argv[1] if len(sys.argv) > 1 else None
    OFXViewerApp(root, initial_file=initial_file)
    root.mainloop()


if __name__ == "__main__":
    main()