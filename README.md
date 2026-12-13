# Mystery Messenger

A macOS desktop app that picks a random phone number, saves it as **Test** in Contacts, and asks Messages to send one text.

## Run

Use Python 3.12 with Tkinter, or run from the project directory with uv.

```bash
uv run phone_numbers.py
```

Configure SMS forwarding from your iPhone and allow your terminal or launcher to automate Contacts and Messages when prompted. You can review these permissions in System Settings → Privacy & Security → Automation.

## How it works

1. Enter numbers with **Add** or Return. Select an entry and click **Remove** to delete it. **Next** includes a number still in the entry field.
2. Draft your message. **Back** keeps the draft while you edit the list.
3. Choose **Send…** and confirm. The app picks one number and saves a new **Test** contact.
4. After Contacts saves the card, the app waits three seconds for the name to refresh, then sends once. A delayed name lookup in Messages cannot block the send. If saving fails, the app stops before sending.

## Privacy and delivery

The app keeps the selection out of its interface and terminal output. Contacts and Messages control their own displays, so the number may still be visible there. Messages may display the number until its contact information refreshes. Each new run creates a fresh contact after confirmation.

A successful send means Messages accepted the request. If the send status is unknown, check Messages before starting over to avoid a duplicate text.

## Tests

Run `python3 -m unittest -v` with Tkinter installed. Tests simulate the interface and macOS calls without changing Contacts or sending texts.

## License and contact

[MIT](LICENSE) · [Denny](mailto:denny@aimh.co) · [AIMH](https://www.aimh.co) · [GitHub](https://github.com/aimhco/random-phone-number-selector/)
