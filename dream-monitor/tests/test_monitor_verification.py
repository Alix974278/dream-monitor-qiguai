"""轮询自动报名的离线回归。仅使用内存数据库和模拟客户端。"""
import unittest
from unittest.mock import Mock, patch

from requests.exceptions import HTTPError

from dmclient import ApiError
from monitor import Monitor
from verification import MANUAL_MESSAGE


class MonitorVerificationTests(unittest.TestCase):
    def setUp(self):
        with patch("monitor.DreamClient"), patch("monitor.Notifier"):
            self.mon = Monitor({
                "api": {}, "db": ":memory:", "detail_cache": Mock(),
                "auto_signup": {"only_ids": ["1", "2"], "min_interval": 0},
            })
        self.addCleanup(self.mon.store.close)
        self.mon.client.uid = "A"
        self.act = {"aid": "1", "name": "活动", "url": "https://example.invalid/1"}
        self.submit = self.mon.client.submit
        self.send = self.mon.notifier.send

    def test_api_error_stops_resubmission_until_reset(self):
        self.submit.side_effect = ApiError("-1", "请提交验证码计算结果")
        self.mon.try_signup(self.act)
        self.mon.try_signup(self.act)
        self.submit.assert_called_once_with("1", data="", remark="")
        self.send.assert_called_once_with("报名需人工验证", f"活动\n{MANUAL_MESSAGE}", self.act["url"])
        self.assertEqual([row["detail"] for row in self.mon.store.recent_events()], [MANUAL_MESSAGE])
        self.mon.store.reset_notified("1")
        self.submit.side_effect = None
        self.submit.return_value = {"signUpId": "ok"}
        self.mon.try_signup(self.act)
        self.assertEqual(self.send.call_args.args[0], "自动报名成功")

    def test_verification_response_is_scoped_to_user_and_activity(self):
        self.submit.return_value = {"msg": "请提交验证码计算结果"}
        self.mon.try_signup(self.act)
        self.mon.try_signup(dict(self.act, aid="2"))
        self.mon.client.uid = "B"
        self.mon.try_signup(self.act)
        self.mon.try_signup(self.act)
        self.assertEqual(self.submit.call_count, 3)
        self.assertEqual([c.args[0] for c in self.send.call_args_list], ["报名需人工验证"] * 3)

    def test_ordinary_failure_does_not_block_later_signup(self):
        self.submit.side_effect = [ApiError("-1", "名额已满"), {"signUpId": "ok"}]
        self.mon.try_signup(self.act)
        self.mon.try_signup(self.act)
        self.assertEqual([c.args[0] for c in self.send.call_args_list], ["自动报名失败", "自动报名成功"])
        self.assertEqual(self.mon.store.recent_events(), [])

    def test_http_error_requires_an_explicit_prompt(self):
        response = Mock(status_code=400)
        response.json.return_value = {"msg": "参数错误"}
        self.submit.side_effect = HTTPError(response=response)
        with self.assertRaises(HTTPError):
            self.mon.try_signup(self.act)
        response.json.return_value = {"msg": "请提交验证码计算结果"}
        self.mon.try_signup(self.act)
        self.mon.try_signup(self.act)
        self.assertEqual(self.submit.call_count, 2)
        self.send.assert_called_once_with("报名需人工验证", f"活动\n{MANUAL_MESSAGE}", self.act["url"])
