#!/usr/bin/env python3
"""Mystery Messenger for macOS."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import random
import subprocess
import tkinter as tk
from tkinter import messagebox, ttk


ADD_CONTACT = '''
on run argv
    set recipientNumber to item 1 of argv
    tell application "Contacts"
        set newContact to make new person with properties {first name:"Test"}
        make new phone at end of phones of newContact with properties {label:"mobile", value:recipientNumber}
        save
    end tell
end run
'''

# Messages may not resolve a participant name until after the first text.
CONTACT_REFRESH_SECONDS = 3
LOGO = Path(__file__).resolve().parent / "assets" / "phone_logo.png"

SEND_SMS = '''
on run argv
    set recipientNumber to item 1 of argv
    set messageBody to item 2 of argv
    tell application "Messages"
        set targetService to 1st account whose service type = SMS
        set targetBuddy to participant recipientNumber of targetService
        send messageBody to targetBuddy
    end tell
end run
'''


def run_script(script, *args, timeout=30):
    # Keep user input out of AppleScript source and diagnostics out of the terminal.
    result = subprocess.run(
        ["/usr/bin/osascript", "-e", script, *args],
        capture_output=True, check=True, timeout=timeout,
    )
    return result.stdout.strip()


class PhoneNumberManager:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Mystery Messenger")
        self.root.minsize(460, 390)
        self.load_logo()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.busy = False
        self.phone_numbers = []
        self.selected = None
        self.build_numbers()
        self.build_message()
        self.show_numbers()

    def load_logo(self):
        self.logo = None
        try:
            image = tk.PhotoImage(master=self.root, file=str(LOGO))
            self.logo = image.subsample(8, 8)
            self.root.iconphoto(True, image)
        except tk.TclError:
            # Older Tk versions may lack PNG or window icon support.
            pass

    def header(self, page, title):
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 10))
        if self.logo is not None:
            ttk.Label(row, image=self.logo).pack(side="left", padx=(0, 12))
        text = ttk.Frame(row)
        text.pack(side="left", fill="x", expand=True)
        ttk.Label(text, text=title, font="TkHeadingFont").pack(anchor="w")
        return text

    def build_numbers(self):
        page = self.numbers = ttk.Frame(self.root, padding=20)
        heading = self.header(page, "Phone numbers")
        ttk.Label(heading, text="One number will be picked at random.").pack(anchor="w")
        row = ttk.Frame(page)
        row.pack(fill="x", pady=12)
        self.entry = ttk.Entry(row)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda event: self.add_number())
        ttk.Button(row, text="Add", command=self.add_number).pack(side="right")
        box = ttk.Frame(page)
        box.pack(fill="both", expand=True)
        scroll = ttk.Scrollbar(box)
        scroll.pack(side="right", fill="y")
        self.listbox = tk.Listbox(box, height=8, exportselection=False,
                                  yscrollcommand=scroll.set)
        self.listbox.pack(fill="both", expand=True)
        scroll.configure(command=self.listbox.yview)
        self.listbox.bind("<BackSpace>", lambda event: self.remove_number())
        self.listbox.bind("<Delete>", lambda event: self.remove_number())
        footer = ttk.Frame(page)
        footer.pack(fill="x", pady=(14, 0))
        ttk.Button(footer, text="Remove", command=self.remove_number).pack(side="left")
        ttk.Button(footer, text="Next", command=self.show_message).pack(side="right")

    def build_message(self):
        page = self.compose = ttk.Frame(self.root, padding=20)
        heading = self.header(page, "Message")
        self.status = ttk.Label(heading)
        self.status.pack(anchor="w")
        self.draft = tk.Text(page, wrap="word", width=40, height=9, undo=True,
                             font="TkTextFont", padx=8, pady=8)
        self.draft.pack(fill="both", expand=True)
        footer = ttk.Frame(page)
        footer.pack(fill="x", pady=(14, 0))
        self.back = ttk.Button(footer, text="Back", command=self.show_numbers)
        self.back.pack(side="left")
        self.send = ttk.Button(footer, text="Send…", command=self.confirm)
        self.send.pack(side="right")

    def show_numbers(self):
        self.compose.pack_forget()
        self.numbers.pack(fill="both", expand=True)
        self.entry.focus_set()

    def add_number(self):
        number = self.entry.get().strip()
        if not number:
            messagebox.showwarning("Missing number", "Enter a phone number.")
            return False
        if number in self.phone_numbers:
            messagebox.showwarning("Duplicate", "This number is already in the list.")
            return False
        self.phone_numbers.append(number)
        self.listbox.insert(tk.END, number)
        self.listbox.see(tk.END)
        self.entry.delete(0, tk.END)
        self.entry.focus_set()
        return True

    def remove_number(self):
        for index in reversed(self.listbox.curselection()):
            self.phone_numbers.pop(index)
            self.listbox.delete(index)

    def show_message(self):
        if self.entry.get().strip() or not self.phone_numbers:
            if not self.add_number():
                return
        self.numbers.pack_forget()
        self.compose.pack(fill="both", expand=True)
        count = len(self.phone_numbers)
        self.status.configure(text=f"Sending to 1 of {count} saved numbers." if count > 1
                              else "Sending to the only number entered.")
        self.draft.focus_set()

    def confirm(self):
        if self.busy:
            return
        body = self.draft.get("1.0", "end-1c").strip()
        if not body:
            messagebox.showwarning("Empty message", "Enter a message first.")
            return
        if not messagebox.askyesno(
            "Send message?", "Save one random number as “Test” and send your message?\n\n"
            "Messages may briefly display the number before the name updates.",
            default=messagebox.NO,
        ):
            return
        self.busy = True
        self.selected = random.choice(self.phone_numbers)
        self.body = body
        for widget in (self.back, self.send, self.draft):
            widget.configure(state="disabled")
        self.start(ADD_CONTACT, "Saving “Test” in Contacts…")

    def start(self, script, status):
        self.status.configure(text=status)
        args = (self.selected, self.body) if script == SEND_SMS else (self.selected,)
        future = self.worker.submit(run_script, script, *args)
        self.root.after(100, self.poll, script, future)

    def poll(self, script, future):
        # All Tk calls stay on the main thread. Never retry a send automatically.
        if not future.done():
            self.root.after(100, self.poll, script, future)
            return
        try:
            future.result()
        except (OSError, subprocess.SubprocessError, ValueError):
            if script == ADD_CONTACT:
                messagebox.showerror("Contact save failed", "No text was sent. Check Contacts "
                                     "and your Automation permissions before trying again.")
            else:
                messagebox.showerror("Send status unknown", "Check Messages before trying "
                                     "again. The text may already have been sent.")
            self.root.destroy()
            return

        if script == ADD_CONTACT:
            self.status.configure(text=f"Contact saved. Sending in {CONTACT_REFRESH_SECONDS} seconds…")
            self.root.after(CONTACT_REFRESH_SECONDS * 1000, self.send_once)
        else:
            messagebox.showinfo("Done", "Messages accepted the text for sending.")
            self.root.destroy()

    def send_once(self):
        self.start(SEND_SMS, "Sending via Messages…")

    def close(self):
        if not self.busy:
            self.root.destroy()
        else:
            self.root.bell()

    def run(self):
        try:
            self.root.mainloop()
        finally:
            self.worker.shutdown(wait=False)


if __name__ == "__main__":
    PhoneNumberManager().run()
