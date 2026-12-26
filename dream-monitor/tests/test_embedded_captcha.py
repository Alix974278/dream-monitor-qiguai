import unittest
from verification import challenge_from_info, extract_challenge

class EmbeddedCaptchaTest(unittest.TestCase):
    def test_yidun_info(self):
        ch = challenge_from_info({"data":{"openCaptcha":True,"captchaId":"abc123"}})
        self.assertTrue(ch["required"]); self.assertEqual(ch["kind"],"yidun"); self.assertEqual(ch["captcha_id"],"abc123")
    def test_arithmetic_info(self):
        ch = challenge_from_info({"data":{"needCaptcha":True,"captchaQuestion":"3+4=?"}})
        self.assertEqual(ch["kind"],"arithmetic"); self.assertEqual(ch["question"],"3+4=?")
    def test_none(self):
        self.assertFalse(challenge_from_info({"data":{}})["required"])
    def test_extract_yidun(self):
        ch = extract_challenge({"code":0,"msg":"请完成验证码","data":{"openCaptcha":1,"captchaId":"x1"}})
        self.assertEqual(ch["kind"],"yidun")

if __name__=="__main__":
    unittest.main()
