"""Offline, read-only detector checks. The small inline fixtures are synthetic PNGs,
not model output. They were independently made with ShieldMnt's reference
invisible-watermark 0.2.0 dwtDct path. No encoder is included or needed here.
"""
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import watermark

try:
    import numpy as np
    from PIL import Image
except ImportError:
    Image = None


# 256 × 256 neutral gray panels. The third one has an unrelated 136-bit signal
# differing by exactly one bit from the V1 token. It must never count as V1.
_FIXTURES = {
    "sd1": (
        "edb21c430f6a59f8a088b4bb90a73e59bfec70046f20ebe41a584cd668be8e28",
        "iVBORw0KGgoAAAANSUhEUgAAAQAAAAEACAIAAADTED8xAAAD0UlEQVR42u3dQW7iQBCG0Z/IZ/B5OW/O"
        "gEQWYUU2mLhFVfd7y2jEMJn55GlXcF2u12uS3Lckudzy5LYnyfb9/PWzfv3R1znr/Yx+/aN/3tHfh9Hv"
        "p9r7f/n1vwILuzyuALAkVwAEAAIAAYAAYLkA7tvjFmn+3E/9vaX64tdHv87Rr4/+fc/6Ppz160e//099"
        "/4f9fbkCEHMAcAYAAYAAQAAgADAH+MR9dK//3utXm0uMfv///n1dAYg5ADgDgABAACAAEACYA5T+ee6i"
        "n2eo9jmKavfjy/z9ugIQcwBwBgABgABAACAAWHsO0OU5P9Wew9Pl/n335zJ5LhDEHACcAUAAIAAQAAgA"
        "Sj8XaNb78fYbNPl34gpAzAHAGQAEAAIAAYAAwBzAc4G8/rT7DVwBiDkAOAOAAEAAIAAQAJgD7I3vT5tj"
        "2G/g8wAQcwBwBgABgABAAAgABNB3z2vsN7DfwHOBIOYA4AwAAgABgABAANBsP8Cscwb7DYp9vsIVgJgD"
        "gDMACAAEAAIAAYA5QIf75Z4LZP+A5wJBzAHAGQAEAAIAAYAAoNx+gGrPHbLfYLH9Bq4AxBwAnAFAACAA"
        "EAAIAMwB9gnvx9tvYL+BKwCYA+C/QCAAEAAIAAQA5gAN9rzab2C/gT3BEHMAcAYAAYAAQAAgAKi6J7jL"
        "z5fbbzDpfgNXAGIOAM4AIAAQAAgABADmACvtkbXfYLH9Bq4AxBwAnAFAACAAEAAIAMwBSu95td/AfgNz"
        "AIg5ADgDgABAACAAEACcPQeY9bny9hsstt/AFYCYA4AzAAgABAACAAGAOcDu587tN5h1v4ErADEHAGcA"
        "EAAIAAQAAgBzgJX2A9hvkLX2G7gCEHMAcAYAAYAAQAAgADAH2Bs8L8h+A/sNPBcIYg4AzgAgABAACAAE"
        "AIfnAG2f+x77Dew38HkAiDkAOAOAAEAAIAAQAALIHPf77Tew3+Ct13EFIOYA4AwAAgABgABAAGAO4LlA"
        "Xn/a/QauAMQcAJwBQAAgABAACADMAfbG96fNMew38HkAiDkAOAOAAEAAIAAEAALou+c19hvYb+C5QBBz"
        "AHAGAAGAAEAAIABoth9g1jmD/QbFPl/hCkDMAcAZAAQAAgABgADAHKDD/XLPBbJ/wHOBIOYA4AwAAgAB"
        "gABAAFBuP0C15w7Zb7DYfgNXAGIOAM4AIAAQAAgABADmAPuE9+PtN7DfwBUAzAHwXyAQAAgABAACAHOA"
        "Bnte7Tew38CeYIg5ADgDgABAACAAEABU3RPc5efL7TeYdL+BKwAxBwBnABAACAAEAAKAuf0A1u+E/N63"
        "8ecAAAAASUVORK5CYII=",
    ),
    "sdxl": (
        "891477c2879c0951d5f340eeffb7e00421c9b3ca6711014726a6f5f5388a64c9",
        "iVBORw0KGgoAAAANSUhEUgAAAQAAAAEACAIAAADTED8xAAADTklEQVR42u3cQW7qQBQAwTbyGTivz8sZ"
        "LJFFWEFYWPLIjly1RBH5SdTiD29407IsVeu9an705jlXTev749++fuvz7PX8ez1+tp/3qOfZ6/HT/71u"
        "wYVNr1cAuCSvAAgABAACAAHA5QJY76+3SPt4n/X3rdY+3k/98+u3Ps/Wx0d/363Pv9e/52y//9G/h9P8"
        "vF4ByBwAnAFAACAAEAAIAMwB5oHvZ49+/L+8b20Oc9DfyysAmQOAMwAIAAQAAgABgDmA++jH/bzmMIP/"
        "Xl4ByBwAnAFAACAAEAAIAMwB3Ee3F8heIMgcAJwBQAAgABAACADsBcp9dHuB7AWCzAHAGQAEAAIAAYAA"
        "wOcB3EfPXiB7gSBzAHAGAAGAAEAAIACwF8heIHMYe4EgcwBwBgABgABAACAAsBfIXiBzGHuBIHMAcAYA"
        "AYAAQAAgALAXyF6gzGG8AkCZA+C/QCAAEAAIAAQA5gDlPnr2AtkLBJkDgDMACAAEAAIAAYC9QLmPbi+Q"
        "vUCQOQA4A4AAQAAgABAA+DyA++j2AtkLBJkDgDMACAAEAAIAAYC9QPYCmcPYCwSZA4AzAAgABAACAAGA"
        "vUD2ApnD2AsEmQOAMwAIAAQAAgABgL1A9gJlDmMvEGQOAF4BEIBfAQIAAYAAwBwg99GzF8heIMgcAJwB"
        "QAAgABAACADsBcp9dHuB7AWCzAHAGQAEAAIAAYAAwOcB3Ee3F8heIMgcAJwBQAAgABAACADMAbIXyBzG"
        "XiDIHACcAUAAIAAQAAgA7AWyF8gcxl4gyBwAnAFAACAAEAAIAOwFshfIHMZeIMgcALwCgABAAAgABADm"
        "ALmPbi+QvUCQOQA4A4AAQAAgABAAmAO4j24vkL1AkDkAOAOAAEAAIAAQAPg8gPvo9gLZCwSZA4AzAAgA"
        "BAACAAGAOUD2ApnD2AsEmQOAMwAIAAQAAgABgL1A9gKZw9gLBJkDgDMACAAEAAIAAYC9QPYCmcNkLxBk"
        "DgDOACAAEAAIAASAAMp9dHuB7AWCzAHAGQAEAAIAAYAAwBwg99HtBbIXCDIHAGcAEAAIAAQAAgCfB3Af"
        "3V4ge4EgcwBwBgABgABAACAAMAewF8gcxl4gyBwAnAFAACAAEAAIAAb5Ae9GjJqORfaIAAAAAElFTkSu"
        "QmCC",
    ),
    "negative": (
        "8fe2b3e4624e9562a2119aed10ce8dd82fffb84b86219490c17dbbafdb84869a",
        "iVBORw0KGgoAAAANSUhEUgAAAQAAAAEACAIAAADTED8xAAAD1ElEQVR42u3dQU4rMRAE0ArKGXzenJcz"
        "RAoLsgobBsZKt/3eEn0N+UDJ2E1cl9vtliSPa5Jc7nlxH0ly/Xz9+Fn//uhzzno9s59/9P87++sw+/VU"
        "e/2/fv5HYGOX5woAW7ICIAAgACAAIACwXQAe1+cRaX6cp34fqf7y47Ofc/Tjsz/vWV+Hs/797Nf/rq//"
        "tO+XFYCYA4A9AAgACAAIAAgAmAO84xzd8//2/Gpzidmv/9+f1wpAzAHAHgAEAAQABAAEAMwBSv89d9H3"
        "M1R7H0W18/gy318rADEHAHsAEAAQABAAEADYew5Q7Z6faufQ3c/vu9/L5F4giDkA2AOAAIAAgACAAEDp"
        "e4FWPY/Xb9Dk58QKQMwBwB4ABAAEAAQABADMAdwL5PnL9htYAYg5ANgDgACAAIAAgACAOcBofD5tjqHf"
        "wPsBIOYAYA8AAgACAAKAAIAA9O15jX4D/QbuBYKYA4A9AAgACAAIAAgANOsHWHXOoN+g2PsrrADEHADs"
        "AUAAQABAAEAAwBygw3m5e4H0D7gXCGIOAPYAIAAgACAAIABQrh+g2r1D+g026zewAhBzALAHAAEAAQAB"
        "AAEAc4Cx4Hm8foPoN7ACEHMAcwD8CgQCAAIAAgACAOYA5Xte9RvoN9ATDDEHAHsAEAAQABAAEACo2hNc"
        "7R4h/Qab9RtYAYg5ANgDgACAAIAAgACAOcBOPbL6DTbrN7ACEHMAsAcAAQABAAEAAQBzgNI9r/oN9BvE"
        "vUAQcwCwBwABAAEAAQABgJPnAKveK6/fYLN+AysAMQcAewAQABAAEAAQADAHGP7uXL/Bqv0GVgBiDgD2"
        "ACAAIAAgACAAYA6wUz+AfoPs1W9gBSDmAGAPAAIAAgACAAIA5gCjwX1B+g30G7gXCGIOAPYAIAAgACAA"
        "IABweA7Q5d56/Qb6DdwLBDEHAHsAEAAQABAAEAAody/Qqufx+g2a/JxYAYg5ANgDgACAAIAAgACAOYB7"
        "gTx/2X4DKwAxBwB7ABAAEAAQABAAMAcYjc+nzTH0G3g/AMQcAOwBQABAAEAAEAAQgL49r9FvoN/AvUAQ"
        "cwCwBwABAAEAAQABgGb9AKvOGfQbFHt/hRWAmAOAPQAIAAgACAAIAJgDdDgvdy+Q/gH3AkHMAcAeAAQA"
        "BAAEAAQAyvUDVLt3SL/BZv0GVgBiDgD2ACAAIAAgACAAYA4wFjyP128Q/QZWAGIOYA6AX4FAAEAAQABA"
        "AMAcoHzPq34D/QZ6giHmAGAPAAIAAgACAAIAVXuCq90jpN9gs34DKwAxBwB7ABAAEAAQABAAWNsXK/eE"
        "KnDQCvAAAAAASUVORK5CYII=",
    ),
}


class TestAvailability(unittest.TestCase):
    def test_no_libraries_is_not_negative(self):
        with mock.patch.dict("sys.modules", {"numpy": None}):
            self.assertEqual(watermark.detect("not-used")["state"], "unavailable")


@unittest.skipUnless(Image, "需要 NumPy 和 Pillow 才能解码图片")
class TestWatermark(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "未命名"

    def check_fixture(self, key, expected_state, marker, bits):
        digest, encoded = _FIXTURES[key]
        original = base64.b64decode(encoded, validate=True)
        self.assertEqual(hashlib.sha256(original).hexdigest(), digest)
        self.path.write_bytes(original)
        result = watermark.detect(self.path)
        self.assertEqual(result["state"], expected_state, result)
        self.assertEqual(result["marker"], marker)
        self.assertEqual(result["bits"], bits)
        json.dumps(result)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_v1(self):
        self.check_fixture("sd1", "detected", "StableDiffusionV1", 136)

    def test_xl(self):
        self.check_fixture("sdxl", "detected", "SDXL", 48)

    def test_one_wrong_bit_is_not_a_hit(self):
        self.check_fixture("negative", "not_detected", "", 0)

    def test_unmarked_and_misleading_filename(self):
        target = self.path.with_name("StableDiffusionV1-SDXL.png")
        rng = np.random.default_rng(25)
        for h, w in [(256, 256), (427, 640), (941, 1672)]:
            random_rgb = rng.integers(0, 256, (h, w, 3), dtype=np.uint8)
            for im in (Image.new("RGB", (w, h), (128, 128, 128)), Image.fromarray(random_rgb)):
                for fmt in ("PNG", "JPEG"):
                    with self.subTest(fmt=fmt, h=h, w=w):
                        im.save(target, format=fmt)
                        before = target.read_bytes()
                        self.assertEqual(watermark.detect(target)["state"], "not_detected")
                        self.assertEqual(target.read_bytes(), before)

    def test_short_or_unreadable(self):
        Image.new("RGB", (64, 64)).save(self.path, "PNG")
        self.assertEqual(watermark.detect(self.path)["state"], "unavailable")
        self.path.write_bytes(b"not an image")
        self.assertEqual(watermark.detect(self.path)["state"], "error")
        self.assertEqual(watermark.detect(self.path.with_name("missing"))["state"], "error")
