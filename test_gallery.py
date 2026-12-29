import ast
import json
from pathlib import Path
from unittest.mock import MagicMock, patch
from types import SimpleNamespace as NS
import sys
import unittest

source = Path(__file__).parent / "frigate_retry/frigate/data_processing/common/face/model.py"
tree = ast.parse(source.read_text(encoding="utf8"))
exec(ast.unparse(next(n for n in tree.body if getattr(n,"name","") == "lab_gallery")))
np = MagicMock()
cv2 = MagicMock()
cv2.imdecode.return_value = NS(shape=(120,120,3))

class Gallery(unittest.TestCase):
    def setUp(self):
        self.http = MagicMock()
        self.session = self.http.Session.return_value.__enter__.return_value
        self.response = self.session.get.return_value.__enter__.return_value
        self.response.status_code = 200
    def test_read_only(self):
        listing = {"train":["a.jpg"],"../x":["b.jpg"],"Test A":["bad/path.png","../x.jpg","a.txt","ok.webp"]}
        self.response.raw.read.side_effect = [json.dumps(listing).encode(), b"image"]
        with patch.dict(sys.modules, requests=self.http):
            self.assertEqual(len(list(lab_gallery())),1)
        self.assertEqual(self.session.get.call_count,2)
        self.assertTrue(self.session.get.call_args.args[0].endswith("/clips/faces/Test%20A/ok.webp"))
        self.assertFalse(self.session.get.call_args.kwargs["allow_redirects"])
        self.session.post.assert_not_called()
    def test_redirect(self):
        self.response.status_code = 302
        with patch.dict(sys.modules, requests=self.http), self.assertRaises(RuntimeError):
            list(lab_gallery())
if __name__ == "__main__":
    unittest.main()
