"""Run without a display, contact changes, or live messages."""

from concurrent.futures import Future
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import subprocess
import unittest
from unittest.mock import MagicMock, patch

import phone_numbers as app


class FlowTests(unittest.TestCase):
    def setUp(self):
        def mock(target):
            patcher = patch(target)
            self.addCleanup(patcher.stop)
            return patcher.start()

        self.dialog = mock("phone_numbers.messagebox")
        self.choice = mock("phone_numbers.random.choice")
        self.choice.return_value = "+12025550100"
        self.run = mock("phone_numbers.subprocess.run")
        self.manager = m = app.PhoneNumberManager.__new__(app.PhoneNumberManager)
        m.root, m.worker = MagicMock(), MagicMock()
        m.status, m.draft, m.send, m.back = [MagicMock() for _ in range(4)]
        m.draft.get.return_value = 'Private "text"\nwith a backslash \\'
        m.busy = False
        m.phone_numbers = [self.choice.return_value, "+12025550101"]

        def submit(fn, *args, **kwargs):
            future = Future()
            try:
                future.set_result(fn(*args, **kwargs))
            except subprocess.SubprocessError as error:
                future.set_exception(error)
            return future

        m.worker.submit.side_effect = submit
        m.root.after.side_effect = lambda delay, fn, *args: fn(*args)

    def execute(self, *results):
        self.run.side_effect = [
            result if isinstance(result, Exception)
            else subprocess.CompletedProcess([], 0, stdout=result)
            for result in results
        ]
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            self.manager.confirm()
        self.assertEqual(output.getvalue(), "")
        return [call.args[0][2] for call in self.run.call_args_list]

    def test_ready_sends_once_and_keeps_data_out_of_script(self):
        self.assertEqual(self.execute(b"", b""),
                         [app.ADD_CONTACT, app.SEND_SMS])
        command = self.run.call_args.args[0]
        self.assertEqual(command[3:], [self.choice.return_value, self.manager.draft.get.return_value])
        self.assertNotIn(self.choice.return_value, command[2])
        self.assertNotIn("Private", command[2])
        self.assertTrue(self.run.call_args.kwargs["capture_output"])
        self.manager.confirm()
        self.assertEqual(self.run.call_count, 2)

    def test_cancel_before_contact(self):
        self.dialog.askyesno.return_value = False
        self.assertEqual(self.execute(), [])
        self.choice.assert_not_called()

    def test_save_schedules_send_without_looking_up_participant_name(self):
        m = self.manager
        m.root.after.side_effect = None
        self.assertEqual(self.execute(b"", b""), [app.ADD_CONTACT])
        _, poll, script, future = m.root.after.call_args.args
        poll(script, future)
        m.root.after.assert_called_with(3000, m.send_once)
        self.assertEqual(self.run.call_count, 1)
        m.send_once()
        self.assertEqual(self.run.call_args.args[0][2], app.SEND_SMS)
        self.choice.assert_called_once()
        self.assertEqual({c.args[0][3] for c in self.run.call_args_list}, {self.choice.return_value})

    @patch("phone_numbers.tk.PhotoImage")
    def test_logo_is_loaded_relative_to_app(self, image):
        self.assertTrue(app.LOGO.is_absolute() and app.LOGO.is_file())
        self.manager.load_logo()
        image.assert_called_once_with(master=self.manager.root, file=str(app.LOGO))
        self.assertIs(self.manager.logo, image.return_value.subsample.return_value)
        self.manager.root.iconphoto.assert_called_once_with(True, image.return_value)

    def test_contact_error_stops_flow(self):
        self.assertEqual(self.execute(subprocess.CalledProcessError(1, "private")), [app.ADD_CONTACT])
        self.dialog.showerror.assert_called_once()

    def test_send_timeout_never_resends(self):
        self.assertEqual(self.execute(b"", subprocess.TimeoutExpired("private", 30)),
                         [app.ADD_CONTACT, app.SEND_SMS])
        self.dialog.showerror.assert_called_once()

    def test_next_includes_first_number_and_remove_updates_list(self):
        m = self.manager
        m.phone_numbers = []
        m.numbers, m.compose, m.listbox, m.entry = [MagicMock() for _ in range(4)]
        m.entry.get.return_value = "  +12025550100 "
        m.show_message()
        m.add_number()
        self.assertEqual(m.phone_numbers, ["+12025550100"])
        m.listbox.curselection.return_value = (0,)
        m.remove_number()
        self.assertEqual(m.phone_numbers, [])
