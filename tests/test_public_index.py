"""UCI discovery tests using local fixtures only."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pwo import datasets, public_index as index
from pwo.common import Stop


class Response(BytesIO):
    status = 200
    headers = {}


def result(data):
    return Response(json.dumps(dict(status=200, data=data)).encode())


def metadata(key, **changes):
    name = "Hydraulic condition monitoring" if key == 447 else "Air quality"
    row = dict(uci_id=key, name=name, abstract="Multiple physical measurements",
               repository_url=f"{index.ORIGIN}/dataset/{key}/example+dataset",
               dataset_doi=f"10.24432/C{key}", num_instances=100, num_features=15,
               variables=[dict(name="pressure")], additional_info=dict(
                   summary="This dataset is for research purposes only."))
    return result(dict(row, **changes))


def page(key):
    return Response((f'<a href="/static/public/{key}/example+dataset.zip" download="archive.zip">'
                     '<a href="https://creativecommons.org/licenses/by/4.0/legalcode">'
                     '(CC BY 4.0) license').encode())


class Discovery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cache = Path(self.temp.name)

    def test_keyword_discovery_and_explicit_ids_are_local_and_cached(self):
        catalogue = [dict(id=360, name="Air quality"), dict(id=387, name="Air quality"),
                     dict(id=447, name="Hydraulic condition monitoring")]
        responses = [result(catalogue),metadata(447),page(447),metadata(360),page(360),
                     metadata(387),page(387)]
        terms = ["air quality", "private-search-marker"]
        with patch.object(datasets,"_open",side_effect=responses) as request:
            records = index.search(terms, [447], self.cache)
            self.assertEqual([r["id"] for r in records], ["uci_447","uci_360"])
            self.assertEqual(index.search(terms, [447], self.cache),records)
            self.assertEqual(index.search([], [387], self.cache)[0]["id"], "uci_387")
            self.assertEqual(index.search(["hydraulic"], [], self.cache),records[:1])
            self.assertEqual(request.call_count,7)
            self.assertNotIn("private-search-marker",str(request.call_args_list))
        self.assertIn("noncommercial research",records[0]["terms"])
        self.assertIn("10.24432/C447",records[0]["citation"])
        self.assertEqual(records[0]["url"],index.ORIGIN+"/static/public/447/example+dataset.zip")
        self.assertEqual(records[0]["variables"],["pressure"])
        self.assertEqual(len(datasets.catalog({"datasets":{r["id"]:r for r in records}})),2)

    def test_untrusted_addresses_and_mismatches_are_never_followed(self):
        for response in [metadata(1,repository_url="https://other.org/dataset/1/item"),
                         metadata(1,repository_url=f"{index.ORIGIN}/dataset/1/../x"),
                         metadata(1,repository_url=f"{index.ORIGIN}/dataset/1/url?query"),
                         metadata(1,dataset_doi=None),metadata(10)]:
            with patch.object(datasets,"_open",return_value=response) as request, tempfile.TemporaryDirectory() as tmp:
                self.assertEqual(index.search([], [1], Path(tmp)),[])
                request.assert_called_once_with(index.ORIGIN+"/api/dataset?id=1")
        for key in ["1", True, -1, 0, 1.0, "https://example.com"]:
            with patch.object(datasets,"_open") as request, self.assertRaises(Stop):
                index.search([], [key], self.cache)
            request.assert_not_called()

    def test_unlicensed_or_wrong_download_and_oversized_pages(self):
        for bad in [page(5), Response(b'<a href="/static/public/1/f.zip" download>'),
                    Response(b"x"*(index.MAX_BYTES+1))]:
            with patch.object(datasets,"_open",side_effect=[metadata(1),bad]), tempfile.TemporaryDirectory() as tmp:
                self.assertEqual(index.search([], [1], Path(tmp)),[])

    def test_fallback_and_query_limits(self):
        with patch.object(datasets,"_open",side_effect=[OSError(),metadata(360),page(360)]):
            self.assertEqual(index.search(["air"],[360],self.cache)[0]["id"],"uci_360")
        with patch.object(datasets,"_open",side_effect=[result(
                [dict(name="Sensor",id=k+100) for k in range(100)])]+[OSError()]*index.MAX_CANDIDATES) as request:
            self.assertEqual(index.search(["sensor"],[],self.cache),[])
            self.assertEqual(request.call_count,1+index.MAX_CANDIDATES)
