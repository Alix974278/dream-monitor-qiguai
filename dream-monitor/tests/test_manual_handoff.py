"""Loopback HTTP tests for handing signup to the official app. All platform calls are mocked."""

import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import gui_server as gs
from users import Users


class ManualHandoffTests(unittest.TestCase):
    uid = "90000001"
    aid = "12345"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.users = Users(Path(temp.name))
        self.users.upsert(uid=self.uid, account="demo", password="fake", token="fake")
        self.cookie = f"{gs.COOKIE}={self.users.new_session(self.uid)}"

        self.client = Mock(spec=gs.DreamClient, uid=self.uid, token="fake")
        self.client.signup_form.return_value = {"list": []}
        hub = gs.Hub.__new__(gs.Hub)  # Skip the real monitor and its startup thread.
        hub.uid, hub.name = self.uid, "测试用户"
        hub.lock = threading.Lock()
        hub.cfg, hub.logs = {}, []
        hub.items = [{"aid": self.aid, "name": "模拟活动"}]
        hub.mine_at, hub._mine_cache = 0.0, []
        hub.mon = SimpleNamespace(client=self.client, cache=Mock(), auth_stale=False)
        globals_patch = patch.multiple(gs, USERS=self.users, SCHED=None, HUBS={self.uid: hub})
        globals_patch.start()
        self.addCleanup(globals_patch.stop)

        self.server = gs.Server(("127.0.0.1", 0), gs.Handler)
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)

    def post(self, path, *, expected=200, **fields):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            body = json.dumps({"aid": self.aid, **fields}).encode("utf-8")
            headers = {"Content-Type": "application/json", "Cookie": self.cookie}
            connection.request("POST", "/api/signup" + path, body, headers)
            response = connection.getresponse()
            result = json.load(response)
            self.assertEqual(response.status, expected, result)
            return result
        finally:
            connection.close()

    def record(self):
        return self.users.auto_get(self.uid, self.aid)

    def timed_reminder(self, status="manual_required"):
        self.users.auto_add(self.uid, self.aid, "模拟活动", 1900000000.0)
        self.users.auto_mark(self.uid, self.aid, status)
        return self.record()["created"]

    def assert_handoff(self):
        result = self.post("")
        self.assertIs(result["ok"], False)
        self.assertEqual(result["status"], "manual_required")
        self.assertTrue(result["error"])

    def check(self, created, detail, confirmed):
        self.client.reset_mock()
        self.client.detail.return_value = detail
        result = self.post("/check", created=created)
        self.assertIs(result["ok"], True)
        self.assertIs(result["confirmed"], confirmed)
        self.assertTrue(result["msg"])
        self.assertEqual(self.client.method_calls, [call.detail(self.aid)])

    def test_form_challenge_stops_before_submit_and_survives_repeat_click(self):
        self.client.signup_form.side_effect = gs.ApiError("-2000", "请提交验证码计算结果")
        self.assert_handoff()
        first = self.record()
        self.assertEqual(first["status"], "manual_now")
        self.assert_handoff()
        self.assertEqual(self.record(), first)
        self.assertEqual(self.client.method_calls, [call.signup_form(self.aid)])

    def test_upgrade_legacy_task_without_resending(self):
        self.timed_reminder()
        self.users.auto_mark(self.uid, self.aid, "failed", "报名失败：请提交验证码计算结果")
        self.users.auto_add(self.uid, "other", "其他任务", 1700000000.0)
        self.users.auto_mark(self.uid, "other", "failed", "名额已满")
        self.users.recover_manual_reminders()
        self.users.recover_manual_reminders()
        self.assertEqual(self.record()["status"], "manual_required")
        self.assertEqual(self.users.auto_get(self.uid, "other")["status"], "failed")
        self.assertEqual(self.users.auto_due(2000000000), [])
        self.assert_handoff()
        self.assertEqual(self.client.method_calls, [])

    def test_regular_signup_still_uses_original_submission(self):
        self.client.submit.return_value = {"signUpId": "42"}
        self.client.detail.return_value = {"activityId": self.aid, "signUpId": "42"}
        result = self.post("")
        self.assertTrue(result["ok"])
        self.client.submit.assert_called_once_with(self.aid, data="[]")
        self.assertIsNone(self.record())

    def test_submit_challenge_then_confirm_removes_immediate_reminder(self):
        self.client.submit.side_effect = gs.ApiError("-2000", "请提交验证码计算结果")
        self.assert_handoff()
        first = self.record()
        self.assertEqual(first["status"], "manual_now")
        self.assert_handoff()
        self.client.signup_form.assert_called_once_with(self.aid)
        self.client.submit.assert_called_once()
        self.check(first["created"], {"activityId": self.aid, "signUpId": "42"}, True)
        self.assertIsNone(self.record())

    def test_form_flag_prevents_submission(self):
        self.client.signup_form.return_value = {"data": {"needCaptcha": True}}
        self.assert_handoff()
        self.assertEqual(self.record()["status"], "manual_now")
        self.assertEqual(self.client.method_calls, [call.signup_form(self.aid)])

    def test_submit_message_in_response_is_not_a_success(self):
        self.client.submit.return_value = {"data": {"msg": "请提交验证码计算结果"}}
        self.assert_handoff()
        self.assertEqual(self.record()["status"], "manual_now")
        self.client.submit.assert_called_once()
        self.client.detail.assert_not_called()

    def test_timed_reminder_blocks_resubmit_then_preserves_success(self):
        created = self.timed_reminder()
        self.assert_handoff()
        self.assertEqual(self.client.method_calls, [])
        self.assertEqual(self.record()["status"], "manual_required")
        self.check(created, {"activityId": int(self.aid), "signUpId": 42}, True)
        self.assertEqual(self.record()["status"], "success")

    def test_unconfirmed_details_never_clear_reminder(self):
        created = self.timed_reminder()
        details = [
            {"activityId": self.aid, "injoin": True, "joinStatus": 1},
            {"activityId": self.aid, "needCaptcha": True, "signUpId": "72"},
            {"activityId": "99999", "signUpId": 42},
            *({"activityId": self.aid, "signUpId": sid}
              for sid in (None, False, True, 0, "0", -1, 1.5, "1.5", "bad")),
        ]
        for detail in details:
            with self.subTest(detail=detail):
                self.check(created, detail, False)
                self.assertEqual(self.record()["status"], "manual_required")
                self.assertEqual(self.record()["created"], created)

    def test_dismiss_only_removes_current_users_matching_reminder(self):
        other = "90000002"
        self.users.auto_add(other, self.aid, "另一用户的活动", 1900000000.0)
        self.users.auto_mark(other, self.aid, "manual_required")
        for status in ("manual_now", "manual_required"):
            with self.subTest(status=status):
                created = self.timed_reminder(status)
                self.post("/dismiss", created=created - 1, expected=409)
                self.assertEqual(self.record()["status"], status)
                self.assertIs(self.post("/dismiss", created=created)["ok"], True)
                self.assertIsNone(self.record())
                self.assertEqual(self.users.auto_get(other, self.aid)["status"], "manual_required")
                self.assertEqual(self.client.method_calls, [])

    def test_replacement_during_check_cannot_be_overwritten_by_old_result(self):
        created = self.timed_reminder()

        def replace_during_read(aid):
            self.users.auto_add(self.uid, aid, "新计划", 1900000300.0)
            return {"activityId": aid, "signUpId": 42}

        self.client.detail.side_effect = replace_during_read
        self.post("/check", created=created, expected=409)
        self.assertEqual(self.client.method_calls, [call.detail(self.aid)])
        self.assertEqual(self.record()["status"], "pending")
        self.assertEqual(self.record()["name"], "新计划")

    def test_expired_session_cannot_check_or_dismiss(self):
        created = self.timed_reminder()
        self.cookie = f"{gs.COOKIE}=expired"
        for path in ("/check", "/dismiss"):
            with self.subTest(path=path):
                self.post(path, created=created, expected=401)
        self.assertEqual(self.record()["status"], "manual_required")
        self.assertEqual(self.client.method_calls, [])

    def test_platform_login_expired_during_check_does_not_trigger_relogin(self):
        created = self.timed_reminder()
        self.client.detail.side_effect = gs.ApiError("10005", "登录已失效")
        self.check(created, None, False)
        self.assertEqual(self.record()["status"], "manual_required")

    def test_token_change_during_check_invalidates_confirmation(self):
        created = self.timed_reminder()

        def switch_token(aid):
            self.client.token = "replacement"
            return {"activityId": aid, "signUpId": 42}

        self.client.detail.side_effect = switch_token
        self.post("/check", created=created, expected=409)
        self.assertEqual(self.client.method_calls, [call.detail(self.aid)])
        self.assertEqual(self.record()["status"], "manual_required")
