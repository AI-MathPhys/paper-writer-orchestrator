"""Exercise the same container and data shapes as UCI 360, 447 and 492 offline."""
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from pwo import tabular
from pwo.common import Stop


class TableTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)/"archive.data"

    def archive(self, files):
        with ZipFile(self.path,"w",ZIP_DEFLATED) as z:
            for name, content in files.items():
                z.writestr(name,content)

    def test_semicolon_decimal_time_and_blank_tail(self):
        self.archive({"AirQualityUCI.csv": "Date;Time;CO(GT);PT08.S1(CO);;\r\n"
                      "02/01/1970;01.30.00;2,6;930;;\r\n03/01/1970;03.00.00;-200;913;;\r\n;;;;;\r\n",
                      "AirQualityUCI.xlsx":b"\0"})
        inv = tabular.inventory(self.path)
        self.assertEqual(len(inv),1)
        self.assertNotIn("930",str(inv))
        self.assertEqual(inv[0]["decimal"],",")
        member = dict(inv[0]["suggested"],missing=[-200])
        names, rows = tabular.read_table(self.path,{"members":[member]})
        self.assertEqual(names,["Date","Time","CO(GT)","PT08.S1(CO)"])
        self.assertEqual(rows,[[86400,5400,2.6,930],[172800,10800,tabular.MISSING,913]])

    def test_zip_gzip_traffic_preserves_repeated_hours_and_explicit_category_order(self):
        data = gzip.compress(b"weather,date_time,traffic_volume\n"
                             b"mist,1970-01-02 00:00:00,7\nclouds,1970-01-02 00:00:00,7\n")
        self.archive({"traffic.csv.gz":data})
        suggested = tabular.inventory(self.path)[0]["suggested"]
        self.assertEqual(tabular.read_table(self.path,suggested)[1],[[86400,7],[86400,7]])
        selected = dict(suggested,columns=[0,"date_time","traffic_volume"],
                        categories={"weather":["clouds","mist"]})
        self.assertEqual(tabular.read_table(self.path,selected)[1],[[1,86400,7],[0,86400,7]])
        with self.assertRaisesRegex(Stop,"codebook"):
            tabular.read_table(self.path,dict(selected,categories={"weather":["clouds"]}))

    def test_csv_index_is_validated_and_never_exposed_as_a_predictor(self):
        table = '"date","y"\n"140","1970-01-02 00:00:00",1\n"141","1970-01-03 00:00:00",0\n'
        self.path.write_text(table)
        spec = tabular.inventory(self.path)[0]["suggested"]
        self.assertEqual(tabular.read_table(self.path,spec), (["date","y"],[[86400,1],[172800,0]]))
        self.path.write_text(table.replace("141","150"))
        with self.assertRaisesRegex(Stop,"row index"):
            tabular.read_table(self.path,spec)
        self.path.write_text(table.replace("date","x"))
        with self.assertRaisesRegex(Stop,"Ambiguous"):
            tabular.inventory(self.path)

    def test_ignore_appledouble_binary_metadata(self):
        self.archive({"kernel.csv":"m,n\n1,2\n3,4\n","__MACOSX/._kernel.csv":b"\x00Mac",
                      "._kernel.csv":b"\x00Mac"})
        self.assertEqual([r["name"] for r in tabular.inventory(self.path)], ["kernel.csv"])

    def test_signal_matrix_and_profile(self):
        self.archive({"PS1.txt":"1\t2\t3\t4\n4\t4\t4\t4\n","profile.txt":"3\t100\t0\n3\t90\t1\n",
                      "description.txt":"These are notes.\nNo column headers."})
        inv = tabular.inventory(self.path)
        self.assertEqual(len(inv),2)
        self.assertFalse(inv[0]["header"])
        names,rows = tabular.read_table(self.path,{"members":[
            {"name":"profile.txt","columns":["c1",2]},
            {"name":"PS1.txt","stats":["mean","std","min","max","first","last","range","rms"]}]})
        self.assertEqual(names[:3],["profile.c1","profile.c2","PS1.mean"])
        self.assertEqual(rows[0],[100,0,2.5,1.25**.5,1,4,1,4,3,7.5**.5])
        self.assertEqual(rows[1],[90,1,4,0,4,4,4,4,0,4])

    def test_reject_misaligned_or_duplicate_matrices(self):
        for other in ("1\t2\n","1\t2\n\n2\t3\n","3\t4\n4\n"):
            self.archive({"x.txt":"1\t2\n2\t3\n","y.txt":other})
            with self.assertRaises(Stop):
                tabular.read_table(self.path,{"members":[{"name":"x.txt"},{"name":"y.txt"}]})
        with self.assertRaisesRegex(Stop,"Duplicate table"):
            tabular.read_table(self.path,{"members":[{"name":"x.txt"},{"name":"x.txt"}]})

    def test_no_headerless_text_values_in_inventory(self):
        self.path.write_bytes(b"participantA,914,1\nparticipantB,88,0\n")
        hint=tabular.inventory(self.path)[0]
        self.assertFalse(hint["header"])
        self.assertNotIn("participant",str(hint))
        self.assertNotIn("914",str(hint))
        self.assertEqual(tabular.read_table(self.path,hint["suggested"])[1],[[914,1],[88,0]])

    def test_flat_gzip_and_wide_auto_stats(self):
        line = ",".join(str(i) for i in range(6000))+"\n"
        self.path.write_bytes(gzip.compress((line*2).encode()))
        inventory=tabular.inventory(self.path)[0]
        self.assertEqual(len(inventory["columns"]),32)
        self.assertEqual(inventory["width"],6000)
        names,rows=tabular.read_table(self.path,inventory["suggested"])
        self.assertEqual(names,["mean","std","min","max"])
        self.assertEqual(rows[1][0],2999.5)
        self.path.write_text("a,b\n-2.1,?\n3,6\n")
        names,rows=tabular.read_table(self.path,{"name":"data","columns":[1,"a"]})
        self.assertEqual(rows,[[tabular.MISSING,-2.1],[6,3]])

    def test_reject_bad_file_and_selection(self):
        self.archive({"clean.csv":"a,b\n3,4\n5,6\n"})
        for bad in ({"name":"../foo.csv"},{"name":"absent.csv"},{"name":"other"},
                    {"columns":["a","a"]},{"columns":[-1]},{"columns":[True]},
                    {"delimiter":"//"},{"stats":["eval"]},{"transform":"pass"}):
            with self.assertRaises(Stop):
                tabular.read_table(self.path,dict({"name":"clean.csv"},**bad))
        for field in ("bad","inf","-1e30","1e100",'""4'):
            self.path.write_text("a,b\n3,4\n5,"+field+"\n")
            with self.assertRaises(Stop):
                tabular.read_table(self.path,{"name":"data"})

    def test_reject_links_and_untrusted_paths(self):
        for name in ("../data.csv","dir/../data.csv","/data.csv","C:\\file.csv","a//b.csv"):
            self.archive({name:"a,b\n1,2\n"})
            with self.assertRaises(Stop):
                tabular.inventory(self.path)
        info=ZipInfo("link.csv")
        info.external_attr=0o120777 << 16
        with ZipFile(self.path,"w") as z:
            z.writestr(info,"target.csv")
        with self.assertRaises(Stop):
            tabular.inventory(self.path)
        self.archive({"x.csv":"1","X.csv":"2"})
        with self.assertRaises(Stop):
            tabular.inventory(self.path)

    def test_stream_budgets_apply_to_inflated_bytes_and_output(self):
        payload=gzip.compress(b"a,b\n"+b"1,2\n"*1000)
        self.archive({"a.csv.gz":payload})
        for constant,limit in (("MAX_MEMBER",128),("MAX_BYTES",256),("MAX_ROWS",100),
                               ("MAX_CELLS",100),("MAX_LINE",2),("MAX_WIDTH",1),("MAX_ARCHIVE",10)):
            with self.subTest(constant=constant),mock.patch.object(tabular,constant,limit), \
                    self.assertRaises(Stop):
                tabular.read_table(self.path,{"name":"a.csv.gz"})
        self.path.write_bytes(payload[:-2])
        with self.assertRaises(Stop):
            tabular.read_table(self.path,{"name":"data.gz"})
