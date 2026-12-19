import unittest,ocr
class ReplyTests(unittest.TestCase):
    def test_negative_answers(self):
        for text in ["AI generated? No.", "Created by AI: FALSE", "A1 generated? Nope!", "AI合成？不是", "由AI生成：否"]:
            self.assertEqual(ocr._kind(text),"no",text)
    def test_do_not_hide_disclosure(self):
        for text in ["AI generated? Yes!", "AI合成", "AI generated. No people depicted.", "AI created: No copyright claim"]:
            self.assertEqual(ocr._kind(text),"yes",text)
    def test_context_wins(self):
        data=[{"text":s,"box":[.1,.1,.5,.1],"confidence":.8} for s in ["Created by AI","Created by AI? No."]]
        self.assertEqual(ocr.classify(data)["status"],'no')
